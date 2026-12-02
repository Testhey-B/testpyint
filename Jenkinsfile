pipeline {
    agent {
        docker {
            image 'python:3.11-slim'
        }
    }

    stages {
        stage('Install Dependencies') {
            steps {
                sh 'pip install --no-cache-dir -r requirements.txt'
            }
        }
        stage('Unit Tests & Coverage') {
            steps {
                sh 'pytest --cov=app --cov-report=term-missing --cov-report=xml:coverage.xml --junitxml=junit_report.xml -v'
            }
        }
    }

    post {
        always {
            junit 'junit_report.xml'
            archiveArtifacts artifacts: 'junit_report.xml,coverage.xml', allowEmptyArchive: true
        }
    }
}
