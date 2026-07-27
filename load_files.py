import sys
import os
import datetime
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Creates a variable with the current date and time
run_time = datetime.datetime.now()
run_time_str = run_time.strftime("%Y-%m-%d %H:%M:%S")

# Read paths from environment variables with fallbacks
db_folder_path = os.getenv("DB_FOLDER_PATH", "./")

def load_to_db(excel_folder_path, file_name):
    db_path = os.path.join(db_folder_path, "powerbi_data.db")

    # Map file names to target table names
    table_mapping = {
        "Supp_Cost.xlsx": "Supp_Cost",
        "PO.xlsx": "PO",
        "Opps All.xlsx": "Opps_All",
        "ICR.xlsx": "ICR",
        "BCAR.xls": "BCAR"
    }

    if file_name not in table_mapping:
        print(f"[{run_time_str}] Error: '{file_name}' is not recognized in file mapping configuration.")
        sys.exit(1)

    table_name = table_mapping[file_name]
    full_file_path = os.path.join(excel_folder_path, file_name)

    if not os.path.exists(full_file_path):
        print(f"[{run_time_str}] Error: File not found: {full_file_path}")
        sys.exit(1)

    try:
        # Fetch the file's current 'Date Modified' timestamp from the shared drive
        mod_time_epoch = os.path.getmtime(full_file_path)
        current_mod_dt = datetime.datetime.fromtimestamp(mod_time_epoch).strftime('%Y-%m-%d %H:%M:%S')

        # Create SQLite database engine with a 30-second timeout
        engine = create_engine(f"sqlite:///{db_path}", connect_args={'timeout': 30})

        # Check if log table exists and if this exact file version was already uploaded
        with engine.connect() as connection:
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS file_sync_log (
                    file_name TEXT PRIMARY KEY,
                    last_modified TEXT
                )
            """))
            
            result = connection.execute(
                text("SELECT last_modified FROM file_sync_log WHERE file_name = :fname"),
                {"fname": file_name}
            ).fetchone()

            if result and result[0] == current_mod_dt:
                print(f"[{run_time_str}] [{file_name}] has not been modified since the last load (Modified: {current_mod_dt}). Skipping upload.")
                return

        print(f"[{run_time_str}] Reading {file_name} from folder...")
        
        # Use header=7 for ICR.xlsx if needed, or default behavior for others
        header_row = 7 if file_name == "ICR.xlsx" else 0
        df = pd.read_excel(full_file_path, header=header_row)

        # Clean whitespace from column names
        df.columns = [str(col).strip() for col in df.columns]

        # Automatically resolve duplicate column names by appending unique suffixes
        cols = pd.Series(df.columns)
        for dup in cols[cols.duplicated()].unique():
            cols[cols[cols == dup].index.values.tolist()] = [dup + '_' + str(i) if i != 0 else dup for i in range(sum(cols == dup))]
        df.columns = cols

        # Drop completely empty rows
        df = df.dropna(how='all')

        # Append the Date Modified timestamp as the last column
        df['File_Creation_Datetime'] = current_mod_dt

        # Clean column names for SQLite/Power BI best practices
        df.columns = (
            df.columns.str.strip()
            .str.replace('#', '', regex=True)
            .str.replace('%', '_Percent', regex=True)
            .str.replace(' ', '_', regex=True)
        )

        print(f"[{run_time_str}] Loading {len(df)} rows with Date Modified [{current_mod_dt}] into SQLite table [{table_name}]...")
        
        try:
            # Attempt normal append
            df.to_sql(table_name, con=engine, if_exists='append', index=False)
        except Exception as sql_err:
            # Fallback for schema mismatch errors (e.g., missing columns like Unnamed:_10)
            print(f"[{run_time_str}] Schema mismatch encountered. Recreating table [{table_name}] to match current file columns...")
            df.to_sql(table_name, con=engine, if_exists='replace', index=False)

        # Update the sync log with the current modification timestamp
        with engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO file_sync_log (file_name, last_modified) 
                    VALUES (:fname, :fmod)
                    ON CONFLICT(file_name) DO UPDATE SET last_modified = :fmod
                """),
                {"fname": file_name, "fmod": current_mod_dt}
            )

        print(f"[{run_time_str}] Successfully processed and loaded {file_name} into [{table_name}]!")

    except Exception as e:
        print(f"[{run_time_str}] Failed to process {file_name}: {e}")
        #raise e

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"[{run_time_str}] Error: No filename provided.")
        print(f"[{run_time_str}] Usage: python load_files.py <filename>")
        sys.exit(1)
        
    file_name = sys.argv[1]
    root_path = os.getenv("DEFAULT_ROOT_PATH", ".")
    load_to_db(root_path, file_name)
