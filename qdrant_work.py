from qdrant_client import QdrantClient

local_client = QdrantClient(url="http://localhost:6333")
cloud_client = QdrantClient(
    
    url="https://ba611540-da56-4e34-b760-42afd964c23a.eu-west-1-0.aws.cloud.qdrant.io",
    api_key="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIiwic3ViamVjdCI6ImFwaS1rZXk6ZWU2YTE5ZGUtMTdkZS00NDUwLTllNGItMTNkOTNkMDU2OTRiIn0.75PKQMF1AjUT6eOtmqkW9c_W_D97ZFhZZ9iKaDQkvaM",
)


local_info = local_client.get_collection("nvidia_reports")
cloud_info = cloud_client.get_collection("nvidia_reports")

print("Local points:", local_info.points_count)
print("Cloud points:", cloud_info.points_count)
print("Local vectors config:", local_info.config.params.vectors)
print("Cloud vectors config:", cloud_info.config.params.vectors)
