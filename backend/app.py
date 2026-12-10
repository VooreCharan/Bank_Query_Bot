from flask import Flask
from flask_cors import CORS
from config import Config
from models.user import db
from flask_jwt_extended import JWTManager

# Import blueprints
from routes.auth import auth_bp
from routes.chat import chat_bp
from routes.updates import updates_bp
from routes.location import location_bp
from routes.tools import tools_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize extensions
    db.init_app(app)
    CORS(app, resources={
        r"/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"]
        }
    })
    jwt = JWTManager(app)
    
    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(chat_bp, url_prefix='/api')
    app.register_blueprint(updates_bp, url_prefix='/api')
    app.register_blueprint(location_bp, url_prefix='/api')
    app.register_blueprint(tools_bp, url_prefix='/api')
    
    # Health check
    @app.route('/api/health')
    def health():
        # Touch the database too, so a scheduled ping keeps Supabase from pausing
        from sqlalchemy import text
        try:
            db.session.execute(text('SELECT 1'))
            database = 'ok'
        except Exception as e:
            print(f"[WARNING] Health check database error: {e}")
            db.session.rollback()
            database = 'error'
        status = 200 if database == 'ok' else 503
        return {'status': 'healthy' if status == 200 else 'degraded',
                'database': database,
                'message': 'BankMitra API is running'}, status
    
    # Print registered routes for debugging
    print("\n" + "="*60)
    print("REGISTERED ROUTES:")
    print("="*60)
    for rule in app.url_map.iter_rules():
        if 'location' in str(rule):
            print(f"✓ {rule.endpoint}: {rule.rule} [{', '.join(rule.methods - {'HEAD', 'OPTIONS'})}]")
    print("="*60 + "\n")
    
    return app

app = create_app()

def protect_tables():
    """On Postgres (Supabase), turn on row level security for the app's tables.

    Supabase exposes tables in the public schema through its web API. With RLS on
    and no policies, that API can't read or write them, while this app, which
    connects directly as the table owner, works as before.
    """
    if db.engine.dialect.name != 'postgresql':
        return
    from sqlalchemy import text
    try:
        with db.engine.begin() as conn:
            for table in db.metadata.sorted_tables:
                schema = table.schema or 'public'
                conn.execute(text(f'ALTER TABLE "{schema}"."{table.name}" ENABLE ROW LEVEL SECURITY'))
        print(f"✓ Row level security on for {len(db.metadata.sorted_tables)} tables")
    except Exception as e:
        print(f"[WARNING] Could not enable row level security: {e}")


def add_missing_columns():
    """Add columns that new versions of the models define to existing tables.

    db.create_all() makes missing tables but never changes existing ones, so a
    column added to a model (e.g. ChatSession.pinned) is added here with ALTER TABLE.
    Only adds nullable columns; never drops or changes anything.
    """
    from sqlalchemy import inspect, text
    inspector = inspect(db.engine)
    dialect = db.engine.dialect
    for table in db.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        existing = {c['name'] for c in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in existing:
                continue
            col_type = column.type.compile(dialect=dialect)
            try:
                with db.engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {col_type}'))
                print(f"✓ Added column {table.name}.{column.name}")
            except Exception as e:
                print(f"[WARNING] Could not add column {table.name}.{column.name}: {e}")


with app.app_context():
    db.create_all()
    add_missing_columns()
    protect_tables()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
