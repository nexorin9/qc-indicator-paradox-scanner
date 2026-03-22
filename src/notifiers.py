"""
通知器模块 - 质控指标悖论扫描器
支持 Slack、钉钉、邮件通知
"""
import json
import logging
import smtplib
from abc import ABC, abstractmethod
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional

import requests

from .config import Config

logger = logging.getLogger(__name__)


class BaseNotifier(ABC):
    """通知器基类"""

    def __init__(self, config: Dict[str, Any]):
        """
        初始化通知器

        Args:
            config: 通知器配置
        """
        self.config = config
        self.enabled = config.get('enabled', False)

    @abstractmethod
    def send(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> bool:
        """
        发送通知

        Args:
            paradoxes: 悖论列表
            stats: 统计信息
            metadata: 元数据（包含医院名、时间等）

        Returns:
            是否发送成功
        """
        pass

    def is_enabled(self) -> bool:
        """检查通知器是否启用"""
        return self.enabled


class SlackNotifier(BaseNotifier):
    """Slack 通知器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.webhook_url = config.get('webhook_url', '')
        self.channel = config.get('channel', '')

    def send(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> bool:
        """发送 Slack 通知"""
        if not self.enabled or not self.webhook_url:
            logger.warning("Slack 通知未启用或未配置 webhook URL")
            return False

        try:
            # 构建消息内容
            message = self._build_message(paradoxes, stats, metadata)

            # 发送 POST 请求
            response = requests.post(
                self.webhook_url,
                data=json.dumps(message),
                headers={'Content-Type': 'application/json'},
                timeout=10
            )

            if response.status_code == 200:
                logger.info("Slack 通知发送成功")
                return True
            else:
                logger.error(f"Slack 通知发送失败: {response.status_code} - {response.text}")
                return False

        except requests.exceptions.RequestException as e:
            logger.error(f"Slack 通知发送失败: {e}")
            return False

    def _build_message(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> Dict[str, Any]:
        """构建 Slack 消息格式"""
        # 构建摘要部分
        total = stats.get('total_count', 0)
        critical = stats.get('by_severity', {}).get('critical', 0)
        high = stats.get('by_severity', {}).get('high', 0)
        medium = stats.get('by_severity', {}).get('medium', 0)
        low = stats.get('by_severity', {}).get('low', 0)

        # 获取最严重的几个悖论
        top_paradoxes = paradoxes[:5] if paradoxes else []

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🚨 质控指标悖论告警",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*医院:*\n{metadata.get('hospital_name', '未知')}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*分析时间:*\n{metadata.get('generated_at', '未知')}"
                    }
                ]
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*悖论总数:*\n{total}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*严重:*\n{critical}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*高:*\n{high}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*中:*\n{medium}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*低:*\n{low}"
                    }
                ]
            }
        ]

        # 添加最严重的悖论详情
        if top_paradoxes:
            blocks.append({
                "type": "divider"
            })
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*Top 严重悖论:*"
                }
            })

            for p in top_paradoxes:
                severity_emoji = {
                    'critical': '🔴',
                    'high': '🟠',
                    'medium': '🟡',
                    'low': '🟢'
                }.get(p.get('severity', 'low'), '⚪')

                pair = p.get('indicator_pair', ['未知', '未知'])
                description = p.get('description', p.get('explanation', '无描述'))

                text = f"{severity_emoji} *{pair[0]}* ↔ *{pair[1]}*\n"
                text += f"   {description[:100]}{'...' if len(description) > 100 else ''}"

                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": text
                    }
                })

        return {"blocks": blocks}


class DingTalkNotifier(BaseNotifier):
    """钉钉通知器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.webhook_url = config.get('webhook_url', '')

    def send(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> bool:
        """发送钉钉通知"""
        if not self.enabled or not self.webhook_url:
            logger.warning("钉钉通知未启用或未配置 webhook URL")
            return False

        try:
            # 构建消息内容
            message = self._build_message(paradoxes, stats, metadata)

            # 发送 POST 请求
            response = requests.post(
                self.webhook_url,
                data=json.dumps(message),
                headers={'Content-Type': 'application/json'},
                timeout=10
            )

            if response.status_code == 200:
                result = response.json()
                if result.get('errcode') == 0:
                    logger.info("钉钉通知发送成功")
                    return True
                else:
                    logger.error(f"钉钉通知发送失败: {result.get('errmsg')}")
                    return False
            else:
                logger.error(f"钉钉通知发送失败: {response.status_code}")
                return False

        except requests.exceptions.RequestException as e:
            logger.error(f"钉钉通知发送失败: {e}")
            return False

    def _build_message(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> Dict[str, Any]:
        """构建钉钉消息格式（Markdown 格式）"""
        total = stats.get('total_count', 0)
        critical = stats.get('by_severity', {}).get('critical', 0)
        high = stats.get('by_severity', {}).get('high', 0)

        # 获取最严重的几个悖论
        top_paradoxes = paradoxes[:3] if paradoxes else []

        content = f"## 🚨 质控指标悖论告警\n\n"
        content += f"**医院:** {metadata.get('hospital_name', '未知')}\n\n"
        content += f"**分析时间:** {metadata.get('generated_at', '未知')}\n\n"
        content += f"---\n\n"
        content += f"### 统计摘要\n\n"
        content += f"- **悖论总数:** {total}\n"
        content += f"- 🔴 严重: {critical}\n"
        content += f"- 🟠 高: {high}\n\n"

        if top_paradoxes:
            content += f"---\n\n"
            content += f"### Top 悖论\n\n"

            for i, p in enumerate(top_paradoxes, 1):
                severity_emoji = {
                    'critical': '🔴',
                    'high': '🟠',
                    'medium': '🟡',
                    'low': '🟢'
                }.get(p.get('severity', 'low'), '⚪')

                pair = p.get('indicator_pair', ['未知', '未知'])
                description = p.get('description', p.get('explanation', '无描述'))

                content += f"{severity_emoji} **{pair[0]}** ↔ **{pair[1]}**\n"
                content += f"> {description[:80]}{'...' if len(description) > 80 else ''}\n\n"

        return {
            "msgtype": "markdown",
            "markdown": {
                "title": "质控指标悖论告警",
                "text": content
            }
        }


class EmailNotifier(BaseNotifier):
    """邮件通知器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.smtp_host = config.get('smtp_host', '')
        self.smtp_port = config.get('smtp_port', 587)
        self.smtp_user = config.get('smtp_user', '')
        self.smtp_password = config.get('smtp_password', '')
        self.from_addr = config.get('from_addr', '')
        self.to_addrs = config.get('to_addrs', [])

    def send(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> bool:
        """发送邮件通知"""
        if not self.enabled:
            logger.warning("邮件通知未启用")
            return False

        if not all([self.smtp_host, self.from_addr, self.to_addrs]):
            logger.warning("邮件通知配置不完整")
            return False

        try:
            # 构建邮件内容
            subject, html_content = self._build_email_content(paradoxes, stats, metadata)

            # 创建邮件
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.from_addr
            msg['To'] = ', '.join(self.to_addrs)

            # 添加 HTML 内容
            html_part = MIMEText(html_content, 'html', 'utf-8')
            msg.attach(html_part)

            # 发送邮件
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                if self.smtp_user and self.smtp_password:
                    server.login(self.smtp_user, self.smtp_password)
                server.sendmail(self.from_addr, self.to_addrs, msg.as_string())

            logger.info(f"邮件通知发送成功至 {len(self.to_addrs)} 个收件人")
            return True

        except smtplib.SMTPException as e:
            logger.error(f"邮件通知发送失败: {e}")
            return False
        except Exception as e:
            logger.error(f"邮件通知发送失败: {e}")
            return False

    def _build_email_content(self, paradoxes: List[Dict], stats: Dict[str, Any], metadata: Dict[str, Any]) -> tuple:
        """构建邮件内容"""
        total = stats.get('total_count', 0)
        critical = stats.get('by_severity', {}).get('critical', 0)
        high = stats.get('by_severity', {}).get('high', 0)
        medium = stats.get('by_severity', {}).get('medium', 0)
        low = stats.get('by_severity', {}).get('low', 0)

        subject = f"🚨 质控指标悖论告警 - {metadata.get('hospital_name', '未知医院')}"

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; }}
                .summary {{ background: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0; }}
                .stat-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 20px 0; }}
                .stat-box {{ text-align: center; padding: 15px; border-radius: 8px; }}
                .stat-critical {{ background: #ff4757; color: white; }}
                .stat-high {{ background: #ff7f50; color: white; }}
                .stat-medium {{ background: #ffa502; color: white; }}
                .stat-low {{ background: #2ed573; color: white; }}
                .paradox-list {{ margin: 20px 0; }}
                .paradox-item {{ background: #fff; border-left: 4px solid #667eea; padding: 15px; margin: 10px 0; border-radius: 4px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
                .severity-critical {{ border-left-color: #ff4757; }}
                .severity-high {{ border-left-color: #ff7f50; }}
                .severity-medium {{ border-left-color: #ffa502; }}
                .severity-low {{ border-left-color: #2ed573; }}
                .footer {{ text-align: center; color: #666; margin-top: 30px; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🚨 质控指标悖论告警</h1>
                    <p>{metadata.get('hospital_name', '未知医院')} - {metadata.get('generated_at', '未知')}</p>
                </div>

                <div class="summary">
                    <h2>📊 统计摘要</h2>
                    <div class="stat-grid">
                        <div class="stat-box stat-critical">
                            <div style="font-size: 24px; font-weight: bold;">{critical}</div>
                            <div>严重</div>
                        </div>
                        <div class="stat-box stat-high">
                            <div style="font-size: 24px; font-weight: bold;">{high}</div>
                            <div>高</div>
                        </div>
                        <div class="stat-box stat-medium">
                            <div style="font-size: 24px; font-weight: bold;">{medium}</div>
                            <div>中</div>
                        </div>
                        <div class="stat-box stat-low">
                            <div style="font-size: 24px; font-weight: bold;">{low}</div>
                            <div>低</div>
                        </div>
                    </div>
                    <p style="text-align: center; font-size: 18px;">
                        共发现 <strong>{total}</strong> 个悖论
                    </p>
                </div>

                <div class="paradox-list">
                    <h2>🔥 最严重的悖论</h2>
        """

        # 添加最严重的悖论
        top_paradoxes = paradoxes[:10] if paradoxes else []
        for p in top_paradoxes:
            severity = p.get('severity', 'low')
            pair = p.get('indicator_pair', ['未知', '未知'])
            description = p.get('description', p.get('explanation', '无描述'))

            html_content += f"""
                <div class="paradox-item severity-{severity}">
                    <h3>{pair[0]} ↔ {pair[1]}</h3>
                    <p><strong>严重程度:</strong> {severity.upper()}</p>
                    <p>{description}</p>
                </div>
            """

        html_content += f"""
                </div>

                <div class="footer">
                    <p>本报告由质控指标悖论扫描器自动生成</p>
                    <p>数据来源: {metadata.get('data_source', '未知')}</p>
                </div>
            </div>
        </body>
        </html>
        """

        return subject, html_content


class NotifierFactory:
    """通知器工厂"""

    @staticmethod
    def create_notifiers(config: Config) -> Dict[str, BaseNotifier]:
        """
        根据配置创建所有通知器

        Args:
            config: 配置对象

        Returns:
            通知器字典 {name: notifier}
        """
        notifiers = {}

        # 获取通知配置
        notifications_config = config.get('notifications', {})
        if not notifications_config.get('enabled', False):
            logger.info("通知功能未启用")
            return notifiers

        channels = notifications_config.get('channels', {})

        # 创建 Slack 通知器
        slack_config = channels.get('slack', {})
        if slack_config.get('enabled', False):
            notifiers['slack'] = SlackNotifier(slack_config)
            logger.info("Slack 通知器已创建")

        # 创建钉钉通知器
        dingtalk_config = channels.get('dingtalk', {})
        if dingtalk_config.get('enabled', False):
            notifiers['dingtalk'] = DingTalkNotifier(dingtalk_config)
            logger.info("钉钉通知器已创建")

        # 创建邮件通知器
        email_config = channels.get('email', {})
        if email_config.get('enabled', False):
            notifiers['email'] = EmailNotifier(email_config)
            logger.info("邮件通知器已创建")

        return notifiers

    @staticmethod
    def send_all(
        notifiers: Dict[str, BaseNotifier],
        paradoxes: List[Dict],
        stats: Dict[str, Any],
        metadata: Dict[str, Any]
    ) -> Dict[str, bool]:
        """
        向所有已启用的通知器发送通知

        Args:
            notifiers: 通知器字典
            paradoxes: 悖论列表
            stats: 统计信息
            metadata: 元数据

        Returns:
            发送结果字典 {notifier_name: success}
        """
        results = {}

        for name, notifier in notifiers.items():
            if notifier.is_enabled():
                logger.info(f"正在发送 {name} 通知...")
                success = notifier.send(paradoxes, stats, metadata)
                results[name] = success
            else:
                logger.debug(f"{name} 通知器未启用，跳过")
                results[name] = False

        return results


def send_notifications(
    paradoxes: List[Dict],
    stats: Dict[str, Any],
    metadata: Dict[str, Any],
    config: Config
) -> Dict[str, bool]:
    """
    便捷函数：发送所有已配置的通知

    Args:
        paradoxes: 悖论列表
        stats: 统计信息
        metadata: 元数据
        config: 配置对象

    Returns:
        发送结果字典
    """
    notifiers = NotifierFactory.create_notifiers(config)
    return NotifierFactory.send_all(notifiers, paradoxes, stats, metadata)
