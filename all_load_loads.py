import os
from datetime import datetime
from dotenv import load_dotenv
import load_files 

# Load environment variables from .env file
load_dotenv()

def parse_backup_date(backup_string: str) -> int:
    # Remove the prefix to isolate the date part (YYYY-MM-DD)
    date_part = backup_string.replace("DataSet-Backup-", "")
    
    # Parse the string into a datetime object
    dt = datetime.strptime(date_part, "%Y-%m-%d")
    
    # Format to DDMMYYYY and convert to integer
    return int(dt.strftime("%d%m%Y"))
 
def check_target_files_in_subfolders(root_dir):
    # Read the start backup string from environment variables
    start_backup_str = os.getenv("START_BACKUP_DATE", "DataSet-Backup-2026-01-23")
    start = parse_backup_date(start_backup_str)
    
    """
    Traverses timestamped subfolders and prints whether each target file exists 
    along with its absolute path (case-insensitive).
    
    :param root_dir: Path to the main folder containing timestamp subfolders.
    """
    # Define targets in lowercase for reliable comparison
    target_filenames = {
        "supp_cost.xlsx",
        "po.xlsx",
        "opps all.xlsx",
        "icr.xlsx",
        "bcar.xls",
    }
    
    # Check if root directory exists
    if not os.path.exists(root_dir):
        print(f"Error: The directory '{root_dir}' does not exist.")
        return

    # Iterate through items in the root directory
    for entry in sorted(os.listdir(root_dir)):
        subfolder_path = os.path.join(root_dir, entry,'PowerBI-DataBase')
        
        # Ensure we are only looking at directories (subfolders)
        if os.path.isdir(subfolder_path):
            if str(entry).startswith("DataSet-Backup-") and parse_backup_date(entry) > start:                    
                print(f"\nSubfolder: {entry}")
                print("-" * 40)
                
                # Get files and create a lowercase lookup set
                try:
                    files_in_folder = os.listdir(subfolder_path)
                    
                    # Map lowercase filename back to its actual name for pretty printing
                    file_map = {f.lower(): f for f in files_in_folder}
                except PermissionError:
                    print("  [Error] Permission denied to access this folder.")
                    continue
                
                # Check each target file (case-insensitive)
                for target in sorted(target_filenames):
                    if target in file_map:
                        actual_name = file_map[target]
                        # Generate absolute path for the found file
                        absolute_file_path = os.path.abspath(os.path.join(subfolder_path, actual_name))
                        
                        try:      
                            load_files.load_to_db(subfolder_path, actual_name)
                        except Exception as e:  
                            # Code that catches any other unexpected errors
                            print(f"An unexpected error occurred: {e}")
                            continue
                    else:
                        print(f"  [MISSING]   {target}")

if __name__ == "__main__":
    # Read the archive parent path from the environment variable (falls back to './old_data' if missing)
    archive_parent = os.getenv("ARCHIVE_PARENT", "./old_data")
    check_target_files_in_subfolders(archive_parent)