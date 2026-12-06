// Pipeline CI/CD : tests, SonarQube, build, publication Docker Hub, deploiement K3s, verification.
// Credentials Jenkins requis (IDs, aucune valeur dans le depot) :
//   dockerhub-creds (user/password), kubeconfig (secret file), sonar-token via la config SonarQube
// Outils : Python 3.11+ avec venv, Docker, kubectl, envsubst, sonar-scanner (tool 'sonar-scanner').
pipeline {
    agent any
    options { timestamps(); disableConcurrentBuilds(); timeout(time: 45, unit: 'MINUTES') }
    environment {
        DOCKERHUB_USER = "${env.DOCKERHUB_USER ?: 'CHANGE_ME'}"
        IMAGE_TAG      = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(8) : 'dev'}"
        IMAGES         = 'backend data_pipeline frontend'
        NAMESPACE      = 'mobility'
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
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        kubectl apply -f k8s/namespace.yaml
                        kubectl apply -f k8s/postgres.yaml -f k8s/cassandra.yaml
                        export DOCKERHUB_USER IMAGE_TAG
                        envsubst < k8s/apps.yaml | kubectl apply -f -
                    '''
                }
            }
        }
        stage('Verification') {
            steps {
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        kubectl -n $NAMESPACE rollout status statefulset/cassandra --timeout=600s
                        for d in backend frontend pipeline; do
                            kubectl -n $NAMESPACE rollout status deployment/$d --timeout=300s
                        done
                        kubectl -n $NAMESPACE get pods,svc,pvc,endpoints
                        kubectl -n $NAMESPACE run smoke-$BUILD_NUMBER --rm -i --restart=Never \
                            --image=curlimages/curl -- -fsS http://backend:8000/api/health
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
