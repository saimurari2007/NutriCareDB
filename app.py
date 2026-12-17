from flask import Flask, render_template
from config import Config
from database.db import close_db, get_db, init_db
from models.activity_model import format_display_date
from models.settings_model import get_settings_dict
from routes.children import children_bp
from routes.dashboard import dashboard_bp
from routes.growth import growth_bp
from routes.inventory import inventory_bp
from routes.meals import meals_bp
from routes.nutrition import nutrition_bp
from routes.reports import reports_bp
from routes.settings import settings_bp


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db(seed_if_empty=True)

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(children_bp)
    app.register_blueprint(growth_bp)
    app.register_blueprint(nutrition_bp)
    app.register_blueprint(meals_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(settings_bp)

    @app.context_processor
    def inject_workspace_context():
        db = get_db()
        app_settings = get_settings_dict(db)
        low_stock_alert_count = db.execute(
            "SELECT COUNT(*) AS cnt FROM inventory_items WHERE quantity <= min_stock"
        ).fetchone()["cnt"]

        def fmt_date(val):
            return format_display_date(val, app_settings.get("date_format", "DD MMM YYYY"))

        return {
            "app_settings": app_settings,
            "nav_low_stock_count": low_stock_alert_count,
            "fmt_date": fmt_date,
        }

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, title="Page not found", message="The page you requested does not exist in NutriCare."), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("error.html", code=500, title="Unexpected error", message="Something went wrong while processing that request."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
