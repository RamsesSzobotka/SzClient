from fastapi import APIRouter,Depends

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/")
def getUser():
    return {"message": "Get user endpoint"}