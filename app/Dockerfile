# Use an official Python runtime as a parent image
#FROM python:3.9-slim@sha256:2c7b4c9e4e5b0c1b3b9f6b6f3b5a8b6e5f7c8d9e6f7a8b9c6d7e8f9a0b1c2d3e

FROM python:3.9-slim-buster
# Set the working directory to /app
WORKDIR /app

# Copy the current directory contents into the container at /app
COPY . /app

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Define environment variable for GOOGLE_API_KEY
ENV GOOGLE_API_KEY="your_google_api_key_here"

# Make port 8000 available to the world outside this container
EXPOSE 8000

# Run the application:
# Uvicorn is a fast ASGI server.
# --host 0.0.0.0 makes the app accessible from outside the container
# --port 8000 specifies the port to listen on
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
