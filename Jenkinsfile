pipeline {
  agent any
  stages {
    stage('Test') {
      steps {
        sh '''
          python3 -m venv .venv
          . .venv/bin/activate
          pip install --timeout 60 --retries 10 -r requirements-dev.txt
          python -m pytest -q --junitxml=test-results.xml
        '''
      }
    }
    stage('Build image') {
      steps {
        sh 'docker build -t incident-tracker:${BUILD_NUMBER} .'
      }
    }
  }
  post {
    always {
      junit 'test-results.xml'
    }
  }
}
