// Pipeline CI/CD : tests, SonarQube, build, publication Docker Hub, deploiement Minikube, verification.
// Credentials Jenkins requis (IDs, aucune valeur dans le depot) :
//   dockerhub-creds (user/password), kubeconfig (secret file), postgres-password et sonar-token (secret text)
// Tous sont crees par jenkins/casc.yaml a partir du fichier .env. Outils fournis par jenkins/Dockerfile.
pipeline {
    agent any
    triggers { pollSCM('H/2 * * * *') }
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
                    uv venv --python 3.11 .venv
                    . .venv/bin/activate
                    uv pip install -q -r requirements-dev.txt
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
                // Le scanner attend le verdict du Quality Gate et echoue s'il est rouge (pas de webhook necessaire).
                withSonarQubeEnv('sonarqube') {
                    sh "sonar-scanner -Dsonar.projectVersion=${IMAGE_TAG} -Dsonar.qualitygate.wait=true -Dsonar.qualitygate.timeout=600"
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
                        if [ "$DH_PASS" = "unset" ]; then
                            # Pas de token Docker Hub : images chargees directement dans Minikube (test local).
                            for c in $IMAGES; do
                                docker save $DOCKERHUB_USER/um-$c:$IMAGE_TAG | docker exec -i minikube docker load
                            done
                        else
                            echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                            for c in $IMAGES; do
                                docker push $DOCKERHUB_USER/um-$c:$IMAGE_TAG
                                docker push $DOCKERHUB_USER/um-$c:latest
                            done
                            docker logout
                        fi
                    '''
                }
            }
        }
        stage('Deploiement') {
            steps {
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG'),
                                 string(credentialsId: 'postgres-password', variable: 'POSTGRES_PASSWORD')]) {
                    sh '''
                        kubectl apply -f k8s/namespace.yaml
                        kubectl -n $NAMESPACE create secret generic mobility-secrets \
                            --from-literal=POSTGRES_PASSWORD="$POSTGRES_PASSWORD" --dry-run=client -o yaml | kubectl apply -f -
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
