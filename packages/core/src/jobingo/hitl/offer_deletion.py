"""Deleting an offer together with the applications that follow it, once the user has seen
the list. It turns down the sends that still wait, so it sits beside the approval queue."""

from jobingo.db import Conn
from jobingo.domain.applications import OfferFollower
from jobingo.hitl.queue import reject
from jobingo.services.applications import delete_application
from jobingo.services.offers import OfferConflictError, delete_offer

_WAITING = ("proposed", "failed")


def list_followers(conn: Conn, user_id: int, offer_id: int) -> list[OfferFollower]:
    """The live applications of an offer, with what the user made for each. The schema
    allows one per offer today."""
    rows = conn.execute(
        """
        SELECT a.id, a.title, a.company_name, a.status,
            (SELECT count(*) FROM cv_drafts d
                WHERE d.user_id = a.user_id AND d.application_id = a.id) AS adapted_cvs,
            (SELECT count(*) FROM letters l
                WHERE l.user_id = a.user_id AND l.application_id = a.id) AS letters,
            (SELECT count(*) FROM pending_actions p
                WHERE p.user_id = a.user_id AND p.application_id = a.id
                    AND p.status = ANY(%s)) AS waiting_sends
        FROM applications a
        WHERE a.user_id = %s AND a.offer_id = %s AND a.deleted_at IS NULL
        ORDER BY a.id
        """,
        (list(_WAITING), user_id, offer_id),
    )
    return [OfferFollower.model_validate(row) for row in rows]


def delete_with_followers(conn: Conn, user_id: int, offer_id: int, confirmed_ids: set[int]) -> bool:
    """The offer is erased, and its applications are deleted as from their own page: hidden,
    with their history and what was sent kept. `confirmed_ids` are the applications the user
    saw in the confirmation. False: no such offer. Raises `OfferConflictError`, and changes
    nothing, when others follow the offer."""
    with conn.transaction():
        # Held until the end, so that no application starts following it meanwhile.
        conn.execute(
            "SELECT 1 FROM offers WHERE user_id = %s AND id = %s FOR UPDATE", (user_id, offer_id)
        )
        followers = {follower.id for follower in list_followers(conn, user_id, offer_id)}
        if confirmed_ids and followers != confirmed_ids:
            raise OfferConflictError(
                "Les candidatures liées à cette offre ont changé. Rechargez la page, puis "
                "recommencez."
            )
        for application_id in confirmed_ids:
            waiting = conn.execute(
                "SELECT id FROM pending_actions"
                " WHERE user_id = %s AND application_id = %s AND status = ANY(%s)",
                (user_id, application_id, list(_WAITING)),
            ).fetchall()
            for action in waiting:
                reject(conn, user_id, action["id"])
            delete_application(conn, user_id, application_id)
        return delete_offer(conn, user_id, offer_id)
