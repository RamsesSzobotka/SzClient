from fastapi import HTTPException
from services.UserService import getUsers


def getAllUserController():
    try:
        return getUsers()
    except HTTPException as e:
        raise 
    except Exception as e:
        raise HTTPException(status_code=500, detail="An unexpected error occurred: " + str(e))