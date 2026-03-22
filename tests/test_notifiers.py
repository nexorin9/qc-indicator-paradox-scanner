"""
通知器模块测试
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
import json

from src.notifiers import (
    BaseNotifier,
    SlackNotifier,
    DingTalkNotifier,
    EmailNotifier,
    NotifierFactory,
    send_notifications,
)


class TestSlackNotifier:
    """Slack 通知器测试"""

    def test_slack_notifier_initialization(self):
        """测试 Slack 通知器初始化"""
        config = {
            'enabled': True,
            'webhook_url': 'https://hooks.slack.com/services/test',
            'channel': '#test'
        }
        notifier = SlackNotifier(config)
        assert notifier.enabled is True
        assert notifier.webhook_url == 'https://hooks.slack.com/services/test'
        assert notifier.channel == '#test'

    def test_slack_notifier_disabled(self):
        """测试 Slack 通知器未启用"""
        config = {
            'enabled': False,
            'webhook_url': 'https://hooks.slack.com/services/test'
        }
        notifier = SlackNotifier(config)
        assert notifier.is_enabled() is False

    def test_slack_build_message(self):
        """测试 Slack 消息构建"""
        config = {
            'enabled': True,
            'webhook_url': 'https://hooks.slack.com/services/test'
        }
        notifier = SlackNotifier(config)

        paradoxes = [
            {
                'indicator_pair': ['抗菌药物使用率', '院内感染率'],
                'severity': 'critical',
                'description': '两个指标同时极低'
            }
        ]
        stats = {
            'total_count': 1,
            'by_severity': {'critical': 1, 'high': 0, 'medium': 0, 'low': 0}
        }
        metadata = {
            'hospital_name': '测试医院',
            'generated_at': '2024-01-01 10:00:00'
        }

        message = notifier._build_message(paradoxes, stats, metadata)

        assert 'blocks' in message
        assert len(message['blocks']) > 0

    @patch('src.notifiers.requests.post')
    def test_slack_send_success(self, mock_post):
        """测试 Slack 发送成功"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_post.return_value = mock_response

        config = {
            'enabled': True,
            'webhook_url': 'https://hooks.slack.com/services/test'
        }
        notifier = SlackNotifier(config)

        paradoxes = []
        stats = {'total_count': 0, 'by_severity': {}}
        metadata = {'hospital_name': '测试医院', 'generated_at': '2024-01-01'}

        result = notifier.send(paradoxes, stats, metadata)
        assert result is True
        mock_post.assert_called_once()

    @patch('src.notifiers.requests.post')
    def test_slack_send_failure(self, mock_post):
        """测试 Slack 发送失败"""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = 'Internal Server Error'
        mock_post.return_value = mock_response

        config = {
            'enabled': True,
            'webhook_url': 'https://hooks.slack.com/services/test'
        }
        notifier = SlackNotifier(config)

        paradoxes = []
        stats = {'total_count': 0, 'by_severity': {}}
        metadata = {'hospital_name': '测试医院', 'generated_at': '2024-01-01'}

        result = notifier.send(paradoxes, stats, metadata)
        assert result is False


class TestDingTalkNotifier:
    """钉钉通知器测试"""

    def test_dingtalk_notifier_initialization(self):
        """测试钉钉通知器初始化"""
        config = {
            'enabled': True,
            'webhook_url': 'https://oapi.dingtalk.com/robot/send?access_token=test'
        }
        notifier = DingTalkNotifier(config)
        assert notifier.enabled is True
        assert 'oapi.dingtalk.com' in notifier.webhook_url

    def test_dingtalk_notifier_disabled(self):
        """测试钉钉通知器未启用"""
        config = {
            'enabled': False,
            'webhook_url': 'https://oapi.dingtalk.com/robot/send?access_token=test'
        }
        notifier = DingTalkNotifier(config)
        assert notifier.is_enabled() is False

    def test_dingtalk_build_message(self):
        """测试钉钉消息构建"""
        config = {
            'enabled': True,
            'webhook_url': 'https://oapi.dingtalk.com/robot/send?access_token=test'
        }
        notifier = DingTalkNotifier(config)

        paradoxes = [
            {
                'indicator_pair': ['床位使用率', '出院率'],
                'severity': 'high',
                'description': '两个指标同时超过95%'
            }
        ]
        stats = {
            'total_count': 1,
            'by_severity': {'critical': 0, 'high': 1, 'medium': 0, 'low': 0}
        }
        metadata = {
            'hospital_name': '测试医院',
            'generated_at': '2024-01-01 10:00:00'
        }

        message = notifier._build_message(paradoxes, stats, metadata)

        assert message['msgtype'] == 'markdown'
        assert '测试医院' in message['markdown']['text']

    @patch('src.notifiers.requests.post')
    def test_dingtalk_send_success(self, mock_post):
        """测试钉钉发送成功"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'errcode': 0, 'errmsg': 'ok'}
        mock_post.return_value = mock_response

        config = {
            'enabled': True,
            'webhook_url': 'https://oapi.dingtalk.com/robot/send?access_token=test'
        }
        notifier = DingTalkNotifier(config)

        paradoxes = []
        stats = {'total_count': 0, 'by_severity': {}}
        metadata = {'hospital_name': '测试医院', 'generated_at': '2024-01-01'}

        result = notifier.send(paradoxes, stats, metadata)
        assert result is True

    @patch('src.notifiers.requests.post')
    def test_dingtalk_send_failure(self, mock_post):
        """测试钉钉发送失败"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'errcode': 400, 'errmsg': '请求失败'}
        mock_post.return_value = mock_response

        config = {
            'enabled': True,
            'webhook_url': 'https://oapi.dingtalk.com/robot/send?access_token=test'
        }
        notifier = DingTalkNotifier(config)

        paradoxes = []
        stats = {'total_count': 0, 'by_severity': {}}
        metadata = {'hospital_name': '测试医院', 'generated_at': '2024-01-01'}

        result = notifier.send(paradoxes, stats, metadata)
        assert result is False


class TestEmailNotifier:
    """邮件通知器测试"""

    def test_email_notifier_initialization(self):
        """测试邮件通知器初始化"""
        config = {
            'enabled': True,
            'smtp_host': 'smtp.example.com',
            'smtp_port': 587,
            'smtp_user': 'user@example.com',
            'smtp_password': 'password',
            'from_addr': 'scanner@example.com',
            'to_addrs': ['admin@example.com', 'manager@example.com']
        }
        notifier = EmailNotifier(config)
        assert notifier.enabled is True
        assert notifier.smtp_host == 'smtp.example.com'
        assert len(notifier.to_addrs) == 2

    def test_email_notifier_disabled(self):
        """测试邮件通知器未启用"""
        config = {
            'enabled': False,
            'smtp_host': 'smtp.example.com'
        }
        notifier = EmailNotifier(config)
        assert notifier.is_enabled() is False

    def test_email_build_content(self):
        """测试邮件内容构建"""
        config = {
            'enabled': True,
            'smtp_host': 'smtp.example.com',
            'smtp_port': 587,
            'smtp_user': 'user@example.com',
            'smtp_password': 'password',
            'from_addr': 'scanner@example.com',
            'to_addrs': ['admin@example.com']
        }
        notifier = EmailNotifier(config)

        paradoxes = [
            {
                'indicator_pair': ['平均住院日', '床位周转次数'],
                'severity': 'medium',
                'description': '趋势矛盾'
            }
        ]
        stats = {
            'total_count': 1,
            'by_severity': {'critical': 0, 'high': 0, 'medium': 1, 'low': 0}
        }
        metadata = {
            'hospital_name': '测试医院',
            'generated_at': '2024-01-01 10:00:00'
        }

        subject, html_content = notifier._build_email_content(paradoxes, stats, metadata)

        assert '测试医院' in subject
        assert '<html>' in html_content
        assert '测试医院' in html_content

    @patch('src.notifiers.smtplib.SMTP')
    def test_email_send_success(self, mock_smtp_class):
        """测试邮件发送成功"""
        mock_server = MagicMock()
        mock_smtp_class.return_value.__enter__ = Mock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = Mock(return_value=False)

        config = {
            'enabled': True,
            'smtp_host': 'smtp.example.com',
            'smtp_port': 587,
            'smtp_user': 'user@example.com',
            'smtp_password': 'password',
            'from_addr': 'scanner@example.com',
            'to_addrs': ['admin@example.com']
        }
        notifier = EmailNotifier(config)

        paradoxes = []
        stats = {'total_count': 0, 'by_severity': {}}
        metadata = {'hospital_name': '测试医院', 'generated_at': '2024-01-01'}

        result = notifier.send(paradoxes, stats, metadata)
        assert result is True


class TestNotifierFactory:
    """通知器工厂测试"""

    def test_create_notifiers_all_disabled(self):
        """测试所有通知器都未启用"""
        mock_config = Mock()
        mock_config.get.return_value = {
            'enabled': False,
            'channels': {
                'slack': {'enabled': False},
                'dingtalk': {'enabled': False},
                'email': {'enabled': False}
            }
        }

        notifiers = NotifierFactory.create_notifiers(mock_config)
        assert len(notifiers) == 0

    def test_create_notifiers_slack_only(self):
        """测试只启用 Slack"""
        mock_config = Mock()
        mock_config.get.return_value = {
            'enabled': True,
            'channels': {
                'slack': {'enabled': True, 'webhook_url': 'https://hooks.slack.com/test'},
                'dingtalk': {'enabled': False},
                'email': {'enabled': False}
            }
        }

        notifiers = NotifierFactory.create_notifiers(mock_config)
        assert 'slack' in notifiers
        assert 'dingtalk' not in notifiers
        assert 'email' not in notifiers

    def test_create_notifiers_all_enabled(self):
        """测试所有通知器都启用"""
        mock_config = Mock()
        mock_config.get.return_value = {
            'enabled': True,
            'channels': {
                'slack': {'enabled': True, 'webhook_url': 'https://hooks.slack.com/test'},
                'dingtalk': {'enabled': True, 'webhook_url': 'https://oapi.dingtalk.com/test'},
                'email': {'enabled': True, 'smtp_host': 'smtp.example.com', 'from_addr': 'a@b.com', 'to_addrs': ['c@d.com']}
            }
        }

        notifiers = NotifierFactory.create_notifiers(mock_config)
        assert 'slack' in notifiers
        assert 'dingtalk' in notifiers
        assert 'email' in notifiers

    @patch.object(SlackNotifier, 'send')
    def test_send_all(self, mock_slack_send):
        """测试发送所有通知"""
        mock_slack_send.return_value = True

        notifiers = {
            'slack': SlackNotifier({'enabled': True, 'webhook_url': 'test'})
        }
        paradoxes = []
        stats = {'total_count': 0, 'by_severity': {}}
        metadata = {'hospital_name': '测试医院', 'generated_at': '2024-01-01'}

        results = NotifierFactory.send_all(notifiers, paradoxes, stats, metadata)
        assert results['slack'] is True


class TestSendNotifications:
    """便捷函数测试"""

    def test_send_notifications_with_disabled_config(self):
        """测试通知功能禁用时"""
        mock_config = Mock()
        mock_config.get.return_value = {
            'enabled': False,
            'channels': {}
        }

        results = send_notifications([], {}, {}, mock_config)
        assert len(results) == 0
