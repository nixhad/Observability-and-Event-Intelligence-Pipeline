FROM python:3.9-slim

WORKDIR /app
COPY generator.py .

# Run the unbuffered python script so logs instantly show up
CMD ["python", "-u", "generator.py"]
