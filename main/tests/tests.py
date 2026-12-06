from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.test import TestCase, Client
import vcr
from open_humans.models import OpenHumansMember
from django.conf import settings

FILTERSET = [('access_token', 'ACCESSTOKEN')]

my_vcr = vcr.VCR(path_transformer=vcr.VCR.ensure_suffix('.yaml'),
                 cassette_library_dir='main/tests/cassettes',
                 # filter_headers=[('Authorization', 'XXXXXXXX')],
                 filter_query_parameters=FILTERSET,
                 filter_post_data_parameters=FILTERSET)

class LoginTestCase(TestCase):
    """
    Test the login logic of the OH API
    """

    def setUp(self):
        settings.DEBUG = True
        settings.OPENHUMANS_APP_BASE_URL = "http://127.0.0.1"
        # self.invalid_token = 'INVALID_TOKEN'
        # self.master_token = 'ACCESSTOKEN'
        # self.project_info_url = 'https://www.openhumans.org/api/direct-sharing/project/?access_token={}'

    # @my_vcr.use_cassette()
    # def test_complete(self):
    #     c = Client()
    #     self.assertEqual(0,
    #                      OpenHumansMember.objects.all().count())
    #     response = c.get("/complete", {'code': 'yourcodehere'})
    #     self.assertEqual(response.status_code, 200)
    #     self.assertTemplateUsed(response, 'main/complete.html')
    #     self.assertEqual(1,
    #                      OpenHumansMember.objects.all().count())


class OAuthStateTests(TestCase):
    """
    The Open Humans login and the Fitbit connection each finish only in the
    browser that started them.
    """

    def setUp(self):
        self.client = Client()

    def state_from(self, response):
        return parse_qs(urlparse(response['Location']).query)['state'][0]

    def test_open_humans_login_sends_a_session_state(self):
        response = self.client.get('/login/oh')

        self.assertEqual(self.state_from(response),
                         self.client.session['oh_oauth2_state'])

    def test_open_humans_callback_without_this_sessions_state_does_not_log_in(self):
        self.client.get('/login/oh')

        with mock.patch('main.views.oh_code_to_member') as code_to_member:
            for params in ({'code': 'attacker'},
                           {'code': 'attacker', 'state': 'forged'}):
                self.client.get('/complete/oh', params)

        code_to_member.assert_not_called()

    def test_open_humans_callback_with_this_sessions_state_exchanges_the_code(self):
        state = self.state_from(self.client.get('/login/oh'))

        with mock.patch('main.views.oh_code_to_member',
                        return_value=None) as code_to_member:
            self.client.get('/complete/oh', {'code': 'c', 'state': state})

        code_to_member.assert_called_once_with(code='c')

    def test_fitbit_authorize_sends_a_session_state(self):
        response = self.client.get('/authorize/fitbit')

        self.assertEqual(self.state_from(response),
                         self.client.session['fitbit_oauth2_state'])

    def test_fitbit_callback_without_this_sessions_state_is_rejected(self):
        self.client.get('/authorize/fitbit')

        with mock.patch('main.views.requests.post') as post:
            for params in ({'code': 'attacker'},
                           {'code': 'attacker', 'state': 'forged'}):
                response = self.client.get('/complete/fitbit', params)
                self.assertEqual(response.status_code, 302)

        post.assert_not_called()

    def test_home_page_links_to_the_login_view(self):
        response = self.client.get('/')

        self.assertContains(response, 'href="/login/oh"')
