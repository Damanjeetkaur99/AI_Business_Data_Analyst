from azure.storage.blob import BlobServiceClient
from config import AZURE_STORAGE_CONNECTION_STRING, CONTAINER_NAME
from datetime import datetime
import os


class AzureStorage:
    def __init__(self):
        self.blob_service_client = BlobServiceClient.from_connection_string(
            AZURE_STORAGE_CONNECTION_STRING
        )

        self.container_client = self.blob_service_client.get_container_client(
            CONTAINER_NAME
        )

    def upload_file(self, uploaded_file):

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        filename = f"{timestamp}_{uploaded_file.name}"

        blob_client = self.container_client.get_blob_client(filename)

        uploaded_file.seek(0)

        blob_client.upload_blob(uploaded_file, overwrite=False)

        return filename