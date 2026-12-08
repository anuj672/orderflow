
pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timestamps()
        skipDefaultCheckout()
    }

    environment {
        DB_PASSWORD = credentials('orderflow-db-password')
        TEST_PROJECT = "orderflow-test"
        PROD_PROJECT = "orderflow"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm

                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()

                    env.APP_IMAGE = "orderflow-api:${env.IMAGE_TAG}"
                }
            }
        }

        stage('Build Docker Image') {
            steps {
                sh '''
                    docker build -t "$APP_IMAGE" .
                '''
            }
        }

        stage('Integration Tests') {
            steps {
                sh '''
                    docker network create "$TEST_PROJECT"
                    set +x
                    docker run -d \
                        --name orderflow-test-db \
                        --network "$TEST_PROJECT" \
                        -e POSTGRES_DB=orderflow \
                        -e POSTGRES_USER=orderflow_admin \
                        -e POSTGRES_PASSWORD="$DB_PASSWORD" \
                        postgres:16

                    for i in $(seq 1 30); do
                        if docker exec orderflow-test-db \
                            pg_isready -U orderflow_admin \
                            -d orderflow; then
                            break
                        fi
                        sleep 2
                    done

                    docker exec -i orderflow-test-db \
                        psql -v ON_ERROR_STOP=1 \
                        -U orderflow_admin -d orderflow \
                        < database/schema.sql

                    docker run -d \
                        --name orderflow-test-api \
                        --network "$TEST_PROJECT" \
                        -e DB_HOST=orderflow-test-db \
                        -e DB_NAME=orderflow \
                        -e DB_USER=orderflow_admin \
                        -e DB_PASSWORD \
                        "$APP_IMAGE"

                    docker exec -i orderflow-test-api \
                        python - <<'PY'
import time
import urllib.request

for i in range(30):
    try:
        urllib.request.urlopen(
            "http://localhost:8000/ready", timeout=5
        )
        break
    except Exception:
        time.sleep(2)
else:
    raise RuntimeError("Application failed readiness check")
PY

                    docker exec -i orderflow-test-api \
                        sh -c 'cat > /tmp/test_api.py' \
                        < tests/test_api.py

                    docker exec orderflow-test-api \
                        python -m pytest /tmp/test_api.py -v
                '''
            }
        }

        stage('Deploy Application') {
            steps {
                sh '''
                    docker compose -p "$PROD_PROJECT" \
                        up -d --no-build --no-deps api
                '''
            }
        }

        stage('Smoke Test') {
            steps {
                sh '''
                    docker compose -p "$PROD_PROJECT" \
                        exec -T api python - <<'PY'
import time
import urllib.request

for i in range(30):
    try:
        for endpoint in ["health", "ready", "claims"]:
            response = urllib.request.urlopen(
                f"http://localhost:8000/{endpoint}",
                timeout=5
            )
            assert response.status == 200

        print("Deployment verified successfully")
        break

    except Exception:
        time.sleep(2)
else:
    raise RuntimeError("Deployment verification failed")
PY
                '''
            }
        }
    }

    post {
        always {
            sh '''
                docker rm -f orderflow-test-api \
                    orderflow-test-db 2>/dev/null || true

                docker network rm "$TEST_PROJECT" \
                    2>/dev/null || true
            '''
        }

        success {
            echo 'OrderFlow deployment successful'
        }

        failure {
            echo 'Pipeline failed. Investigate before promotion.'
        }
    }
}
