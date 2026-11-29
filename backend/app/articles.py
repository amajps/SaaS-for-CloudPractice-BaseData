from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from .auth import CurrentUser
from .database import tenant_connection
from .schemas import Article, ArticleSummary, ChangeDepartment, CreateArticle, Error, PlanLimitError, PlanUsage

router = APIRouter(prefix="/api", tags=["Knowledge base"], responses={401: {"model": Error}})
ARTICLE_ERRORS = {403: {"model": Error}, 404: {"model": Error}, 422: {"model": Error}}


def check_department(user, department):
    if user["role"] != "Admin" and user["department"] != department:
        raise HTTPException(403, "This department is outside your access permissions.")


def get_article(db, user, article_id):
    row = db.execute(
        "SELECT * FROM articles WHERE tenant_id = ? AND id = ?",
        (user["tenant_id"], str(article_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Article not found.")
    check_department(user, row["department"])
    return dict(row)


def count_articles(db, user):
    return db.execute(
        "SELECT COUNT(*) FROM articles WHERE tenant_id = ?", (user["tenant_id"],)
    ).fetchone()[0]


@router.get("/usage", response_model=PlanUsage)
def usage(user: CurrentUser):
    with tenant_connection(user) as db:
        return {**dict(user), "current": count_articles(db, user)}


@router.get("/articles", response_model=list[ArticleSummary], responses={422: {"model": Error}})
def list_articles(user: CurrentUser, search: str = Query("", max_length=200)):
    query = "SELECT id, title, department, author, created_at FROM articles WHERE tenant_id = ?"
    params = [user["tenant_id"]]
    if user["role"] != "Admin":
        query += " AND department = ?"
        params.append(user["department"])
    if term := search.strip().casefold():
        query += " AND (instr(casefold(title), ?) > 0 OR instr(casefold(body), ?) > 0)"
        params.extend([term, term])
    with tenant_connection(user) as db:
        db.create_function("casefold", 1, str.casefold, deterministic=True)
        return [dict(row) for row in db.execute(query + " ORDER BY created_at DESC, id", params)]


@router.post("/articles", response_model=Article, status_code=201,
             responses={403: {"model": Error}, 409: {"model": PlanLimitError}, 422: {"model": Error}})
def create_article(payload: CreateArticle, user: CurrentUser):
    department = payload.department or user["department"]
    if department is None:
        raise HTTPException(422, "Select an article department.")
    check_department(user, department)
    with tenant_connection(user) as db:
        # Acquire the write lock before counting, across all users and departments.
        db.execute("BEGIN IMMEDIATE")
        limit = user["article_limit"]
        current = count_articles(db, user)
        if limit is not None and current >= limit:
            return JSONResponse(status_code=409, content={
                "error": "PLAN_LIMIT_REACHED",
                "message": f"Your subscription plan allows a maximum of {limit} stored articles.",
                "limit": limit,
                "current": current,
            })
        article_id = uuid4()
        db.execute(
            """INSERT INTO articles (id, tenant_id, title, body, department, author_id, author, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(article_id), user["tenant_id"], payload.title, payload.body, department,
             user["id"], user["username"], datetime.now(UTC).isoformat()),
        )
        return get_article(db, user, article_id)


@router.get("/articles/{article_id}", response_model=Article, responses=ARTICLE_ERRORS)
def read_article(article_id: UUID, user: CurrentUser):
    with tenant_connection(user) as db:
        return get_article(db, user, article_id)


@router.delete("/articles/{article_id}", status_code=204, responses=ARTICLE_ERRORS)
def delete_article(article_id: UUID, user: CurrentUser):
    with tenant_connection(user) as db:
        db.execute("BEGIN IMMEDIATE")
        get_article(db, user, article_id)
        db.execute("DELETE FROM articles WHERE tenant_id = ? AND id = ?",
                   (user["tenant_id"], str(article_id)))


@router.patch("/articles/{article_id}/department", response_model=Article, responses=ARTICLE_ERRORS)
def change_department(article_id: UUID, payload: ChangeDepartment, user: CurrentUser):
    with tenant_connection(user) as db:
        db.execute("BEGIN IMMEDIATE")
        get_article(db, user, article_id)
        if user["role"] != "Admin":
            raise HTTPException(403, "Only organisation administrators can change departments.")
        db.execute("UPDATE articles SET department = ? WHERE tenant_id = ? AND id = ?",
                   (payload.department, user["tenant_id"], str(article_id)))
        return get_article(db, user, article_id)
