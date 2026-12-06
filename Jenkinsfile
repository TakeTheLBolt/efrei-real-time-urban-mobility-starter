// Pipeline CI/CD : tests, SonarQube, build, publication Docker Hub, deploiement Docker, verification.
// Credentials Jenkins requis (IDs, aucune valeur dans le depot) :
//   dockerhub-creds (user/password), postgres-password et grafana-password (secret text),
//   sonar-token via la config SonarQube
// Jenkins tourne sur la VM de deploiement (acces au socket Docker).
// Outils : Python 3.11+ avec venv, Docker et plugin compose, curl, sonar-scanner (tool 'sonar-scanner').
pipeline {
    agent any
    options { timestamps(); disableConcurrentBuilds(); timeout(time: 45, unit: 'MINUTES') }
    environment {
        DOCKERHUB_USER = "${env.DOCKERHUB_USER ?: 'CHANGE_ME'}"
        IMAGE_TAG      = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(8) : 'dev'}"
        IMAGES         = 'backend data_pipeline frontend'
    }
    stages {
        stage('Checkout') {
            steps { checkout scm }
        }
        stage('Preparation') {
            steps {
                sh '''
                    python3 -m venv .venv
                    . .venv/bin/activate
                    pip install -q -r requirements-dev.txt
                '''
            }
        }
        stage('Tests') {
            steps {
                sh '''
                    . .venv/bin/activate
                    pytest --cov --cov-report=xml --cov-report=term --junitxml=junit.xml
                '''
            }
            post { always { junit 'junit.xml' } }
        }
        stage('Analyse qualite') {
            steps {
                script { scannerHome = tool 'sonar-scanner' }
                withSonarQubeEnv('sonarqube') {
                    sh "${scannerHome}/bin/sonar-scanner -Dsonar.projectVersion=${IMAGE_TAG}"
                }
                timeout(time: 10, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }
        stage('Build Docker') {
            steps {
                sh '''
                    for c in $IMAGES; do
                        docker build -f $c/Dockerfile -t $DOCKERHUB_USER/um-$c:$IMAGE_TAG -t $DOCKERHUB_USER/um-$c:latest .
                    done
                '''
            }
        }
        stage('Publication') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                                                  usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
                    sh '''
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                        for c in $IMAGES; do
                            docker push $DOCKERHUB_USER/um-$c:$IMAGE_TAG
                            docker push $DOCKERHUB_USER/um-$c:latest
                        done
                        docker logout
                    '''
                }
            }
        }
        stage('Deploiement') {
            steps {
                withCredentials([string(credentialsId: 'postgres-password', variable: 'POSTGRES_PASSWORD'),
                                 string(credentialsId: 'grafana-password', variable: 'GRAFANA_PASSWORD')]) {
                    sh '''
                        export DOCKERHUB_USER IMAGE_TAG
                        docker compose pull backend frontend pipeline
                        docker compose up -d --remove-orphans
                    '''
                }
            }
        }
        stage('Verification') {
            steps {
                withCredentials([string(credentialsId: 'postgres-password', variable: 'POSTGRES_PASSWORD'),
                                 string(credentialsId: 'grafana-password', variable: 'GRAFANA_PASSWORD')]) {
                    sh '''
                        export DOCKERHUB_USER IMAGE_TAG
                        docker compose ps
                        for i in $(seq 1 60); do
                            curl -fsS http://localhost:8000/api/health && exit 0
                            sleep 10
                        done
                        docker compose logs --tail 50 backend pipeline
                        exit 1
                    '''
                }
            }
        }
    }
    post {
        failure { echo 'Pipeline en echec : voir les logs de l etape en rouge.' }
        always  { sh 'docker image prune -f || true' }
    }
}
