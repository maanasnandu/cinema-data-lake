import io
import os
import boto3
import pandas as pd


RAW_BUCKET = "cinema-data-lake-raw-mm";
PROCESSED_BUCKET = "cinema-data-lake-processed-mm"


s3_client = boto3.client("s3")

def read_s3_excel(bucket: str, key: str) -> io.BytesIO:
    """Download an Excel file from S3 into an in-memory buffer."""
    print(f"Reading s3://{bucket}/{key}...")
    response = s3_client.get_object(Bucket=bucket, Key=key)
    return io.BytesIO(response["Body"].read())


def upload_df_to_s3_csv(df: pd.DataFrame, bucket: str, key: str):
    """Upload a Pandas DataFrame directly to S3 as a CSV."""
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=csv_buffer.getvalue().encode("utf-8")
    )
    print(f"Saved processed dataset to s3://{bucket}/{key}")


def clean_cinemas_2024(excel_buffer: io.BytesIO) -> pd.DataFrame:
    """Clean the 2024 active theaters directory."""
    df = pd.read_excel(excel_buffer, sheet_name="2024", header=4)
    df = df.dropna(subset=["NAutoC"]).copy()

    df = df.rename(columns={
        "NAutoC": "cinema_id",
        "NomEtab": "cinema_name",
        "Ecrans": "screen_count",
        "fauteuils": "seating_capacity",
        "DEPCOM": "insee_code",
        "COMMUNE": "city",
        "genre": "venue_type",
        "AE": "is_art_house",
        "3D": "has_3d"
    })

    # Standardize data types
    df["screen_count"] = pd.to_numeric(df["screen_count"], errors="coerce").fillna(0).astype(int)
    df["seating_capacity"] = pd.to_numeric(df["seating_capacity"], errors="coerce").fillna(0).astype(int)
    df["is_art_house"] = df["is_art_house"].map({"OUI": True, "NON": False}).fillna(False)
    df["has_3d"] = df["has_3d"].map({"OUI": True, "NON": False}).fillna(False)

    return df[[
        "cinema_id", "cinema_name", "city", "insee_code",
        "screen_count", "seating_capacity", "venue_type",
        "is_art_house", "has_3d"
    ]]


def clean_monthly_seasonality(excel_buffer: io.BytesIO) -> pd.DataFrame:
    """Clean monthly attendance and reshape into tidy time-series format."""
    df = pd.read_excel(excel_buffer, sheet_name="mois", header=6)
    
    # Rename immediately so we can filter easily
    df = df.rename(columns={
        "Entrées (millions)": "year",
        "janvier": "january", "février": "february", "mars": "march",
        "avril": "april", "mai": "may", "juin": "june",
        "juillet": "july", "août": "august", "septembre": "september",
        "octobre": "october", "novembre": "november", "décembre": "december"
    })

    # The Fix: Drop rows where 'year' is NaN, then force the column to numeric. 
    # 'coerce' will turn string headers like 'Recettes guichet' into NaN.
    # Then we drop those new NaNs, leaving ONLY valid years.
    df = df.dropna(subset=["year"])
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df = df.dropna(subset=["year"])
    
    # Now it is safe to convert to integer
    df["year"] = df["year"].astype(int)

    # Melt months from wide to long format
    months = [
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december"
    ]
    
    df_long = pd.melt(
        df,
        id_vars=["year"],
        value_vars=months,
        var_name="month",
        value_name="total_metric" # Changed from total_admissions since it contains revenue too
    )

    df_long["total_metric"] = pd.to_numeric(df_long["total_metric"], errors="coerce").fillna(0)

    return df_long

def main():
    # 1. Process Active Cinema Venues (2024)
    cinema_key = "exploitation_liste_des_etablissements_actifs.xlsx"
    cinema_buffer = read_s3_excel(RAW_BUCKET, cinema_key)
    df_cinemas_clean = clean_cinemas_2024(cinema_buffer)
    upload_df_to_s3_csv(df_cinemas_clean, PROCESSED_BUCKET, "cinemas_2024_cleaned.csv")

    # 2. Process Monthly Trends & Seasonality
    trends_key = "Frequentation_et_films_dans_les_salles_de_cinema.xlsx"
    trends_buffer = read_s3_excel(RAW_BUCKET, trends_key)
    df_seasonality_clean = clean_monthly_seasonality(trends_buffer)
    upload_df_to_s3_csv(df_seasonality_clean, PROCESSED_BUCKET, "monthly_cinema_seasonality.csv")

    print("\nETL Job Completed Successfully!")


if __name__ == "__main__":
    main()