import os
import requests

class APIError(Exception):
    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status

class API:
    def __init__(self, token=None):
        self.url = os.getenv('API_BASE_URL', 'http://127.0.0.1:8000/api').rstrip('/')
        self.token = token

    def call(self, method, path, data=None, params=None):
        headers = {'Authorization': f'Bearer {self.token}'} if self.token else {}
        try:
            response = requests.request(method, self.url + path, json=data, params=params,
                                        headers=headers, timeout=15)
        except requests.RequestException as exc:
            raise APIError('Backend unreachable. Start PHP and MySQL, then retry.') from exc
        try:
            payload = response.json()
        except ValueError as exc:
            raise APIError('Backend returned an invalid response.', response.status_code) from exc
        if not response.ok:
            raise APIError(payload.get('error', 'Request failed.'), response.status_code)
        return payload['data']
