FROM python:3.12-alpine

WORKDIR /loadgenerator

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY locustfile.py .

ENTRYPOINT locust --host=http://${FRONTEND_ADDR} --headless -u ${USERS:-10} -r ${RATE:-1}
