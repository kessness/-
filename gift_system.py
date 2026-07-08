"""
礼物系统 - 一键解锁 + 无限赠送
"""
from datetime import datetime


class GiftSystem:
    def __init__(self, db):
        self.db = db

    def unlock_all_gifts(self, char_id):
        """一键解锁全部礼物（每种999个）"""
        gifts = self.db.get_all_gifts()
        for gift in gifts:
            self.db.add_gift_to_inventory(char_id, gift['id'], quantity=999)
        return len(gifts)

    def send_gift(self, char_id, gift_id):
        """赠送礼物并返回好感加成"""
        gift = self.db.get_gift(gift_id)
        if not gift:
            return None, "礼物不存在"

        # 无限赠送，不扣除库存
        self.db.add_gift_to_inventory(char_id, gift_id, quantity=1)

        # 返回加成值
        bonus = gift.get('affection_bonus', 10)
        return bonus, gift

    def get_available_gifts(self, char_id):
        """获取可用礼物列表（全部已解锁）"""
        gifts = self.db.get_all_gifts()
        inventory = self.db.get_gift_inventory(char_id)

        # 构建礼物状态
        inv_map = {item['gift_id']: item.get('quantity', 0) for item in inventory}

        result = []
        for gift in gifts:
            result.append({
                **gift,
                'quantity': inv_map.get(gift['id'], 0),
                'available': True,  # 一键解锁后全部可用
            })

        return result

    def get_gift_stats(self, char_id):
        """获取礼物统计"""
        inventory = self.db.get_gift_inventory(char_id)
        total_given = sum(item.get('quantity', 0) for item in inventory)
        total_bonus = sum(
            item.get('quantity', 0) * item.get('affection_bonus', 0)
            for item in inventory
        )
        return {
            'total_gifts_given': total_given,
            'total_affection_bonus': total_bonus,
            'unique_gifts': len(inventory),
        }
