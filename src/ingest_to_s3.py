import boto3
import os


def upload_raw_data_to_s3(file_path, bucket_name, obj_name=None):
    if obj_name is None:
        obj_name = os.path.basename(file_path)

    s3_client = boto3.client('s3')

    try:
        print(f"Uploading {file_path} to {bucket_name}/{obj_name}")
        s3_client.upload_file(file_path, bucket_name, obj_name)
        print("Upload successful")
    
    except Exception as e:
        print(f"Error uploading file: {e}")

if __name__ == "__main__":
    RAW_BUCKET_NAME = "cinema-data-lake-raw-mm"

    current_dir = os.path.dirname(os.path.abspath(__file__))
    raw_data_dir = os.path.join(current_dir, "..", "data","raw")

    files_to_upload=["exploitation_liste_des_etablissements_actifs.xlsx", "Frequentation_et_films_dans_les_salles_de_cinema.xlsx" ]

    for file in files_to_upload:
        full_local_path = os.path.join(raw_data_dir, file)

        if os.path.exists(full_local_path):
            upload_raw_data_to_s3(full_local_path, RAW_BUCKET_NAME)
        else:
            print(f"File not found locally {file}")