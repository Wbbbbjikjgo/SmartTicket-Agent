"""
槽位填充 Agent
复用 EntityExtractor 完成实体抽取与完整性检查，缺失时自动追问
"""
import logging

from preprocess.entity_extraction.extractor import EntityExtractor

logger = logging.getLogger(__name__)


class SlotFillingAgent:
    """槽位填充 Agent（复用 EntityExtractor 的 extract + check_completeness）"""

    # 必填槽位：问题类型、问题描述、紧急程度
    REQUIRED_SLOTS = ["problem_type", "description", "urgency"]
    CONFIDENCE_THRESHOLD = 0.7

    # 需要从抽取结果中沉淀到槽位的字段
    SLOT_FIELDS = [
        "problem_type",
        "description",
        "urgency",
        "product",
        "device",
        "error_code",
        "user_id",
    ]

    def __init__(self):
        self.extractor = EntityExtractor()
        self.slots = {}  # 已填充的槽位

    def fill(self, user_input: str, context: dict = None,
             existing_slots: dict = None) -> dict:
        """
        从用户输入中填充槽位（复用 EntityExtractor）
        existing_slots: 上一轮已累积的槽位（多轮追问场景下由 graph 的 state 传入）
        返回: {"slots": dict, "complete": bool, "follow_up": str or None,
               "missing_slots": list}
        """
        # 以传入的累积槽位为基础（多轮），否则沿用实例内槽位
        base_slots = dict(existing_slots) if existing_slots is not None else dict(self.slots)

        # 合并上下文（多轮追问补充的信息拼接到本轮输入）
        merged_input = user_input
        if context:
            extra = " ".join(str(v) for v in context.values() if v)
            if extra:
                merged_input = f"{user_input} {extra}"

        try:
            extracted = self.extractor.extract(merged_input)

            # 用本轮抽取结果增量更新累积槽位（空字段不覆盖旧值）
            merged_slots = dict(base_slots)
            for field in self.SLOT_FIELDS:
                value = extracted.get(field)
                if value:
                    merged_slots[field] = value

            # 对「累积后的槽位」做完整性检查（而非仅本轮抽取结果）
            check_input = dict(merged_slots)
            for key in ("problem_type_confidence", "description_confidence"):
                if key in extracted:
                    check_input[key] = extracted[key]
            completeness = self.extractor.check_completeness(check_input)

            # 同步实例槽位（兼容旧接口）
            self.slots = merged_slots

            return {
                "slots": merged_slots,
                "complete": completeness["complete"],
                "follow_up": completeness["follow_up_question"],
                "missing_slots": completeness["missing_slots"],
            }
        except Exception as e:
            logger.error(f"槽位填充失败: {e}")
            return {
                "slots": base_slots,
                "complete": False,
                "follow_up": "请描述您遇到的问题，包括问题类型、具体情况和紧急程度。",
                "missing_slots": self.REQUIRED_SLOTS,
            }

    def reset(self):
        """重置槽位"""
        self.slots = {}

    def get_filled_slots(self) -> dict:
        """获取已填充的槽位"""
        return self.slots.copy()
