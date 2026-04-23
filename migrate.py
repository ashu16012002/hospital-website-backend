import sqlalchemy
from database import engine

def migrate():
    with engine.connect() as conn:
        print("Starting migrations...")
        
        # Helper to add column if not exists
        def add_column_if_not_exists(table, column, type_def):
            try:
                # PostgreSQL information_schema lookup
                query = sqlalchemy.text("SELECT column_name FROM information_schema.columns WHERE table_name=:table AND column_name=:column;")
                result = conn.execute(query, {"table": table, "column": column})
                if not result.fetchone():
                    print(f"Adding {column} column to {table} table...")
                    conn.execute(sqlalchemy.text(f"ALTER TABLE {table} ADD COLUMN {column} {type_def};"))
                    conn.commit()
                else:
                    print(f"Column '{column}' already exists in '{table}' table.")
            except Exception as e:
                print(f"Error adding {column} to {table}: {e}")

        # Add DOCTOR to userrole enum if it exists as a type
        try:
            print("Ensuring DOCTOR role exists in userrole enum...")
            # This is specific to PostgreSQL native enums
            # We use a try-except because it might fail if already exists or if not a native enum
            conn.execute(sqlalchemy.text("ALTER TYPE userrole ADD VALUE 'Doctor';"))
            conn.commit()
        except Exception as e:
            print(f"Note: Could not add 'Doctor' to userrole enum (it might already exist or isn't a native type): {e}")

        add_column_if_not_exists('users', 'age', 'INTEGER')
        add_column_if_not_exists('users', 'phone', 'VARCHAR(20)')
        add_column_if_not_exists('doctors', 'phone', 'VARCHAR(20)')
        add_column_if_not_exists('doctors', 'email', 'VARCHAR(255)')
        add_column_if_not_exists('doctors', 'user_id', 'INTEGER REFERENCES users(id)')
        add_column_if_not_exists('appointments', 'fee', 'INTEGER DEFAULT 500')
        
        print("Migration process completed.")

if __name__ == "__main__":
    migrate()
