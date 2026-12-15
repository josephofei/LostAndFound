"""One JSON envelope for the API, preserving existing browser field names."""

from flask import jsonify, request
from flask_wtf.csrf import CSRFError
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException
from models import db


def failure(status, message):
    return jsonify(success=False, error=message, message=message, status=status), status


def configure(app):
    @app.errorhandler(CSRFError)
    def csrf_error(error):
        return failure(400, "Refresh this page and try again.")

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.set_data(failure(error.code, error.description)[0].get_data())
        response.content_type = "application/json"
        return response

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        db.session.rollback()
        app.logger.error("Database operation failed (%s)", type(error).__name__)
        return failure(500, "Database operation failed.")

    @app.errorhandler(500)
    def unexpected(error):
        return failure(500, "Request failed.")

    @app.after_request
    def finalize(response):
        if (
            request.path.startswith("/api/")
            and response.is_json
            and response.status_code < 300
        ):
            data = response.get_json()
            if isinstance(data, list):
                data = {"items": data}
            if "success" not in data:
                response.set_data(app.json.dumps({"success": True, **data}))
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "same-origin",
            }
        )
        return response
