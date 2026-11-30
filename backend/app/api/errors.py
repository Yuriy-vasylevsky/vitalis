from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.services.analytics_read import ReadError


def install_handlers(app):
    @app.exception_handler(ReadError)
    async def read_error(request,error):
        return JSONResponse(status_code=error.status,content={'error':{'code':error.code,'message':error.message}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request,error):
        return JSONResponse(status_code=422,content={'error':{'code':'invalid_request','message':'Перевірте формат профілю, дат і параметрів запиту.'}})
