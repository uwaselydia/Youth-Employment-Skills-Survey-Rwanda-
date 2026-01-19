import pandas as pd
import requests
import io
import psycopg2
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# Kobo credentials
KOBO_USERNAME = os.getenv("KOBO_USERNAME")
KOBO_PASSWORD = os.getenv("KOBO_PASSWORD")
KOBO_CSV_URL = "https://kf.kobotoolbox.org/api/v2/assets/a5o3KnyB3WdM73CwtAcZYt/export-settings/esqtPTJh7XWhinQJfsTP6He/data.csv"

# PostgreSQL credentials
PG_HOST = os.getenv("PG_HOST")
PG_DATABASE = os.getenv("PG_DATABASE")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")
PG_PORT = os.getenv("PG_PORT")

# Schema and table details
schema_name = "youth"
table_name = "youth_employment"

# Step 1: Fetch data from Kobo Toolbox
print("Fetching data from KoboToolbox...") 
response = requests.get(KOBO_CSV_URL, auth=HTTPBasicAuth(KOBO_USERNAME, KOBO_PASSWORD))

if response.status_code == 200:
    print("✅ Data fetched successfully")
    csv_data = io.StringIO(response.text)
    df = pd.read_csv(csv_data, sep=';', on_bad_lines='skip') 
    
    # Step 2: Clean and transform data
    print("\nProcessing data...")
    df.columns = [col.strip().replace(" ", "").replace("&", "and").replace("-", "") for col in df.columns]
    
    # Clean Experience
    if "Experience" in df.columns:
        df["Experience"] = df["Experience"].fillna("0-1 years")
    
    # Convert start and end to datetime
    if "start" in df.columns:
        df["start"] = pd.to_datetime(df["start"], errors="coerce")
    
    if "end" in df.columns:
        df["end"] = pd.to_datetime(df["end"], errors="coerce")
    
    # Create date column from 'end' timestamp (or you can use 'start')
    if "end" in df.columns:
        df["date"] = pd.to_datetime(df["end"], errors="coerce").dt.date
    elif "start" in df.columns:
        df["date"] = pd.to_datetime(df["start"], errors="coerce").dt.date
    else:
        df["date"] = None
    
    # Step 3: Upload to PostgreSQL
    print("\nUploading data to PostgreSQL...")
    conn = psycopg2.connect(
        host=PG_HOST,
        database=PG_DATABASE,
        user=PG_USER,
        password=PG_PASSWORD,
        port=PG_PORT
    )
    cur = conn.cursor()
    
    # Create schema if it doesn't exist
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name};")
    
    # Drop and Recreate table
    cur.execute(f"DROP TABLE IF EXISTS {schema_name}.{table_name};")
    cur.execute(f"""
        CREATE TABLE {schema_name}.{table_name} (
            id SERIAL PRIMARY KEY,
            "start" TIMESTAMP,
            "end" TIMESTAMP,
            "date" DATE,
            Age VARCHAR(50),          
            Gender VARCHAR(20),         
            Province VARCHAR(100),      
            Education VARCHAR(100),     
            Employment VARCHAR(100),    
            JobSector VARCHAR(100),    
            Skills TEXT,                
            Experience VARCHAR(50),     
            Income VARCHAR(50),         
            Training VARCHAR(10),       
            TrainingType VARCHAR(255),  
            Challenges TEXT  
        );       
    """)
    
    # Insert data row by row
    insert_query = f"""
        INSERT INTO {schema_name}.{table_name} (
            "start", "end", "date", Age, Gender, Province, Education, Employment,
            JobSector, Skills, Experience, Income, Training, TrainingType, Challenges
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    
    row_count = 0
    for _, row in df.iterrows():
        # Convert pandas NaT to None for PostgreSQL
        start_val = None if pd.isna(row.get("start")) else row.get("start")
        end_val = None if pd.isna(row.get("end")) else row.get("end")
        date_val = None if pd.isna(row.get("date")) else row.get("date")
        
        cur.execute(insert_query, (
            start_val,
            end_val,
            date_val,
            row.get("Age"),
            row.get("Gender"),
            row.get("Province"),
            row.get("Education"),
            row.get("Employment"),
            row.get("JobSector"),
            row.get("Skills"),
            row.get("Experience"),
            row.get("Income"),
            row.get("Training"),
            row.get("TrainingType"),
            row.get("Challenges")
        ))
        row_count += 1
    
    conn.commit()
    cur.close()
    conn.close()
    print(f"✅ Data successfully loaded into PostgreSQL! ({row_count} rows inserted)")
    
else:
    print(f"❌ Failed to fetch data. Status code: {response.status_code}")