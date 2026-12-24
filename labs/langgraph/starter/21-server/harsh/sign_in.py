"""Who may talk to the server, and who may read which thread. Named under "auth" in service.json."""
from langgraph_sdk import Auth

auth = Auth()
TOKENS = {"token-of-98220": "98220", "token-of-70300": "70300"}  # a real service asks its login service


@auth.authenticate
async def who_is_it(authorization: str | None) -> str:
    """Runs before every request. The answer is the name of the person who asks."""
    phone = TOKENS.get((authorization or "").removeprefix("Bearer "))
    if phone is None:
        raise Auth.exceptions.HTTPException(status_code=401, detail="Please sign in.")
    return phone


@auth.on
async def only_your_own(ctx: Auth.types.AuthContext, value: dict) -> dict:
    """Runs before anything is created, read or searched."""
    owner = {"owner": ctx.user.identity}
    if value.get("metadata") is not None:
        value["metadata"].update(owner)  # what is new gets the mark of its owner
    return owner  # and a request finds only what carries this mark
