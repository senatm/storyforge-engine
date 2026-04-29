"""
AI驱动的交互式叙事游戏引擎
核心特性：
1. 动态剧情生成（非预设分支树）
2. NPC记忆与情感系统
3. 世界观一致性维护
4. 长上下文压缩与关键节点持久化
"""

import json
import random
import hashlib
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Callable, Any
from enum import Enum
import re


class EmotionType(Enum):
    """情感类型"""
    JOY = "喜悦"
    SADNESS = "悲伤"
    ANGER = "愤怒"
    FEAR = "恐惧"
    TRUST = "信任"
    DISGUST = "厌恶"
    SURPRISE = "惊讶"
    NEUTRAL = "中性"


class RelationshipLevel(Enum):
    """关系等级"""
    HOSTILE = -2    # 敌对
    UNFRIENDLY = -1 # 不友好
    NEUTRAL = 0     # 中立
    FRIENDLY = 1    # 友好
    CLOSE = 2       # 亲密


@dataclass
class Memory:
    """记忆单元"""
    content: str
    timestamp: str
    importance: float  # 0-1，重要性评分
    emotional_tag: EmotionType
    related_entities: List[str] = field(default_factory=list)
    memory_id: str = field(default_factory=lambda: hashlib.md5(
        f"{datetime.now().isoformat()}{random.random()}".encode()
    ).hexdigest()[:8])

    def to_dict(self) -> dict:
        return {
            "memory_id": self.memory_id,
            "content": self.content,
            "timestamp": self.timestamp,
            "importance": self.importance,
            "emotional_tag": self.emotional_tag.value,
            "related_entities": self.related_entities
        }


@dataclass
class EmotionalState:
    """情感状态"""
    primary_emotion: EmotionType
    intensity: float  # 0-1
    cause: str
    duration: int = 1  # 持续回合数

    def decay(self) -> 'EmotionalState':
        """情感衰减"""
        new_intensity = max(0, self.intensity - 0.1)
        new_duration = self.duration + 1
        if new_intensity < 0.2:
            return EmotionalState(EmotionType.NEUTRAL, 0.0, "情感自然消退")
        return EmotionalState(self.primary_emotion, new_intensity, self.cause, new_duration)


@dataclass
class NPC:
    """非玩家角色"""
    name: str
    role: str  # 角色定位
    personality_traits: List[str]  # 性格特征
    background: str
    emotional_state: EmotionalState = field(default_factory=lambda: EmotionalState(
        EmotionType.NEUTRAL, 0.0, "初始状态"
    ))
    memories: List[Memory] = field(default_factory=list)
    relationship_with_player: RelationshipLevel = RelationshipLevel.NEUTRAL
    relationship_score: float = 0.0  # -100 到 100
    knowledge_base: List[str] = field(default_factory=list)  # 角色已知信息
    goals: List[str] = field(default_factory=list)  # 角色目标

    def add_memory(self, content: str, importance: float, emotion: EmotionType, 
                   entities: List[str]) -> None:
        """添加记忆"""
        memory = Memory(
            content=content,
            timestamp=datetime.now().isoformat(),
            importance=importance,
            emotional_tag=emotion,
            related_entities=entities
        )
        self.memories.append(memory)
        # 保持记忆上限，按重要性淘汰
        if len(self.memories) > 20:
            self.memories.sort(key=lambda m: m.importance, reverse=True)
            self.memories = self.memories[:20]

    def get_relevant_memories(self, context: str, top_k: int = 5) -> List[Memory]:
        """获取与当前上下文相关的记忆（简化版语义匹配）"""
        # 实际应用中可使用嵌入向量相似度
        scored_memories = []
        context_words = set(context.lower().split())

        for memory in self.memories:
            score = memory.importance
            memory_words = set(memory.content.lower().split())
            overlap = len(context_words & memory_words)
            score += overlap * 0.1
            scored_memories.append((score, memory))

        scored_memories.sort(reverse=True, key=lambda x: x[0])
        return [m for _, m in scored_memories[:top_k]]

    def update_relationship(self, delta: float, reason: str) -> None:
        """更新与玩家的关系"""
        self.relationship_score = max(-100, min(100, self.relationship_score + delta))

        if self.relationship_score <= -50:
            self.relationship_with_player = RelationshipLevel.HOSTILE
        elif self.relationship_score <= -20:
            self.relationship_with_player = RelationshipLevel.UNFRIENDLY
        elif self.relationship_score >= 50:
            self.relationship_with_player = RelationshipLevel.CLOSE
        elif self.relationship_score >= 20:
            self.relationship_with_player = RelationshipLevel.FRIENDLY
        else:
            self.relationship_with_player = RelationshipLevel.NEUTRAL

        # 记录关系变化记忆
        emotion = EmotionType.JOY if delta > 0 else EmotionType.ANGER if delta < 0 else EmotionType.NEUTRAL
        self.add_memory(
            f"与玩家的关系因'{reason}'发生变化，当前好感度：{self.relationship_score:.1f}",
            abs(delta) / 100,
            emotion,
            ["玩家"]
        )

    def generate_response(self, player_input: str, world_context: 'WorldContext') -> str:
        """基于记忆和情感生成回复"""
        relevant_memories = self.get_relevant_memories(player_input)
        memory_context = "\n".join([
            f"- {m.content}（情感：{m.emotional_tag.value}）" 
            for m in relevant_memories
        ]) if relevant_memories else "无相关记忆"

        # 情感影响语气
        emotion_modifier = ""
        if self.emotional_state.intensity > 0.5:
            if self.emotional_state.primary_emotion == EmotionType.ANGER:
                emotion_modifier = "（语气愤怒）"
            elif self.emotional_state.primary_emotion == EmotionType.JOY:
                emotion_modifier = "（语气愉悦）"
            elif self.emotional_state.primary_emotion == EmotionType.FEAR:
                emotion_modifier = "（语气颤抖）"

        # 关系影响态度
        attitude = ""
        if self.relationship_with_player == RelationshipLevel.HOSTILE:
            attitude = "充满敌意地"
        elif self.relationship_with_player == RelationshipLevel.CLOSE:
            attitude = "亲切地"
        elif self.relationship_with_player == RelationshipLevel.FRIENDLY:
            attitude = "友好地"

        # 构建回复（模拟LLM生成，实际应调用大模型API）
        response = self._simulate_llm_response(
            player_input, memory_context, emotion_modifier, attitude, world_context
        )

        # 情感自然衰减
        self.emotional_state = self.emotional_state.decay()

        return response

    def _simulate_llm_response(self, player_input: str, memory_context: str,
                               emotion_modifier: str, attitude: str,
                               world_context: 'WorldContext') -> str:
        """模拟LLM生成回复（实际项目中替换为真实API调用）"""
        templates = {
            "商人": [
                f"{attitude}说道：'这位客人，{emotion_modifier}我记着您之前提过{random.choice(self.knowledge_base) if self.knowledge_base else '一些事情'}。这次来是想谈什么生意？'",
                f"{attitude}打量着你：'{emotion_modifier}我可得提醒您，这城里的规矩您也是知道的...'",
            ],
            "守卫": [
                f"{attitude}握紧武器：'{emotion_modifier}站住！报上名来！'",
                f"{attitude}放松了警惕：'{emotion_modifier}原来是你，有什么事？'",
            ],
            "学者": [
                f"{attitude}推了推眼镜：'{emotion_modifier}根据我的研究，{random.choice(self.knowledge_base) if self.knowledge_base else '这个现象'}确实很有趣。'",
                f"{attitude}沉思片刻：'{emotion_modifier}您提到的让我想起了古籍中的记载...'",
            ],
            "神秘人": [
                f"{attitude}低声说：'{emotion_modifier}我观察你很久了，{random.choice(self.memories).content if self.memories else '你很不一般'}。'",
                f"{attitude}露出意味深长的笑容：'{emotion_modifier}命运之轮已经开始转动了...'",
            ]
        }

        role_templates = templates.get(self.role, templates["神秘人"])
        base_response = random.choice(role_templates)

        # 根据世界观一致性修正
        if world_context:
            base_response = world_context.ensure_consistency(base_response)

        return f"【{self.name}】{base_response}\n[当前好感度：{self.relationship_score:.0f}/100 | 关系：{self.relationship_with_player.name}]"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "role": self.role,
            "personality": self.personality_traits,
            "background": self.background,
            "emotional_state": {
                "emotion": self.emotional_state.primary_emotion.value,
                "intensity": self.emotional_state.intensity
            },
            "relationship": self.relationship_with_player.name,
            "relationship_score": self.relationship_score,
            "memory_count": len(self.memories)
        }


@dataclass
class WorldRule:
    """世界观规则"""
    category: str  # 魔法体系/社会结构/地理/历史等
    description: str
    constraints: List[str]  # 约束条件
    exceptions: List[str] = field(default_factory=list)  # 例外情况

    def check_violation(self, content: str) -> Optional[str]:
        """检查内容是否违反规则"""
        content_lower = content.lower()
        for constraint in self.constraints:
            # 简化检查：如果内容包含与约束矛盾的描述
            # 实际应用中需要更复杂的逻辑或LLM判断
            violation_keywords = {
                "魔法需要消耗魔力": ["不消耗魔力", "无限魔力", "无需代价"],
                "平民不得进入王城": ["平民进入王城", "偷偷潜入王城"],
                "龙已灭绝": ["活着的龙", "龙的巢穴", "龙族"],
            }
            for keyword, violations in violation_keywords.items():
                if keyword in constraint:
                    for v in violations:
                        if v in content_lower:
                            return f"违反规则[{self.category}]：{constraint} - 检测到'{v}'"
        return None


class WorldContext:
    """世界观上下文管理器"""
    def __init__(self, setting: str):
        self.setting = setting  # 世界设定概述
        self.rules: List[WorldRule] = []
        self.established_facts: List[str] = []  # 已确立的事实
        self.current_location: str = "起始地点"
        self.time: str = "第一天"
        self.global_events: List[Dict] = []

    def add_rule(self, rule: WorldRule) -> None:
        """添加世界观规则"""
        self.rules.append(rule)

    def add_fact(self, fact: str) -> None:
        """添加已确立事实"""
        if fact not in self.established_facts:
            self.established_facts.append(fact)

    def ensure_consistency(self, content: str) -> str:
        """确保内容符合世界观一致性"""
        violations = []
        for rule in self.rules:
            violation = rule.check_violation(content)
            if violation:
                violations.append(violation)

        if violations:
            # 自动修正或标记（简化处理：添加一致性警告）
            content += f"\n[世界观一致性警告：{'; '.join(violations)}]"

        return content

    def get_context_summary(self) -> str:
        """获取世界观摘要"""
        return f"""
=== 世界观摘要 ===
设定：{self.setting}
当前地点：{self.current_location}
时间：{self.time}
已确立事实：{', '.join(self.established_facts[-5:]) if self.established_facts else '无'}
"""


class NarrativeEngine:
    """叙事引擎核心"""
    def __init__(self):
        self.world = None
        self.npcs: Dict[str, NPC] = {}
        self.player_name: str = "冒险者"
        self.story_history: List[Dict] = []
        self.current_scene: str = ""
        self.plot_points: List[str] = []  # 关键剧情节点
        self.choice_history: List[Dict] = []

    def initialize_world(self, setting: str) -> None:
        """初始化世界"""
        self.world = WorldContext(setting)
        print(f"世界初始化完成：{setting}")

    def add_world_rule(self, category: str, description: str, 
                       constraints: List[str]) -> None:
        """添加世界规则"""
        if not self.world:
            raise ValueError("请先初始化世界")
        rule = WorldRule(category, description, constraints)
        self.world.add_rule(rule)

    def create_npc(self, name: str, role: str, personality: List[str],
                   background: str, knowledge: List[str] = None,
                   goals: List[str] = None) -> NPC:
        """创建NPC"""
        npc = NPC(
            name=name,
            role=role,
            personality_traits=personality,
            background=background,
            knowledge_base=knowledge or [],
            goals=goals or []
        )
        self.npcs[name] = npc
        return npc

    def process_player_input(self, input_text: str) -> Dict[str, Any]:
        """处理玩家输入"""
        timestamp = datetime.now().isoformat()

        # 解析意图（简化版，实际应用使用NLP）
        intent, target_npc, action_type = self._parse_intent(input_text)

        # 更新世界状态
        self.world.add_fact(f"玩家{action_type}：{input_text}")

        # 生成场景描述
        scene_desc = self._generate_scene_description()

        # NPC响应
        npc_responses = {}
        if target_npc and target_npc in self.npcs:
            npc = self.npcs[target_npc]
            response = npc.generate_response(input_text, self.world)
            npc_responses[target_npc] = response

            # 根据玩家行为更新NPC情感和关系
            self._update_npc_from_interaction(npc, input_text, action_type)
        else:
            # 无特定目标时，周围NPC可能主动交互
            for name, npc in self.npcs.items():
                if random.random() < 0.3:  # 30%概率主动搭话
                    npc_responses[name] = npc.generate_response(input_text, self.world)

        # 记录历史
        event = {
            "timestamp": timestamp,
            "player_input": input_text,
            "intent": intent,
            "scene": scene_desc,
            "npc_responses": npc_responses,
            "world_state": self.world.get_context_summary()
        }
        self.story_history.append(event)

        # 检查关键剧情节点
        self._check_plot_points(input_text, npc_responses)

        # 生成动态选项
        choices = self._generate_choices(scene_desc, npc_responses)

        return {
            "scene_description": scene_desc,
            "npc_responses": npc_responses,
            "choices": choices,
            "world_context": self.world.get_context_summary()
        }

    def _parse_intent(self, input_text: str) -> tuple:
        """解析玩家意图"""
        text = input_text.lower()

        # 动作类型识别
        action_keywords = {
            "对话": ["说", "问", "谈", "告诉", "询问"],
            "攻击": ["打", "杀", "攻击", "战斗"],
            "给予": ["给", "送", "交", "递"],
            "调查": ["看", "检查", "搜索", "调查"],
            "移动": ["去", "走", "进入", "离开"]
        }

        action_type = "其他"
        for act, keywords in action_keywords.items():
            if any(k in text for k in keywords):
                action_type = act
                break

        # NPC目标识别
        target_npc = None
        for name in self.npcs.keys():
            if name in input_text:
                target_npc = name
                break

        return f"{action_type}_{target_npc or 'none'}", target_npc, action_type

    def _update_npc_from_interaction(self, npc: NPC, input_text: str, 
                                      action_type: str) -> None:
        """根据交互更新NPC状态"""
        # 简化版情感计算
        emotion_map = {
            "对话": (EmotionType.NEUTRAL, 0.1),
            "攻击": (EmotionType.ANGER, 0.8),
            "给予": (EmotionType.JOY, 0.5),
            "调查": (EmotionType.SURPRISE, 0.2),
        }

        emotion, intensity = emotion_map.get(action_type, (EmotionType.NEUTRAL, 0.1))
        npc.emotional_state = EmotionalState(emotion, intensity, f"玩家{action_type}")

        # 关系更新
        if action_type == "攻击":
            npc.update_relationship(-30, "遭到玩家攻击")
        elif action_type == "给予":
            npc.update_relationship(+15, "收到玩家赠礼")
        elif action_type == "对话":
            # 根据对话内容判断
            if any(word in input_text for word in ["谢谢", "感谢", "帮助"]):
                npc.update_relationship(+5, "礼貌的对话")
            elif any(word in input_text for word in ["混蛋", "去死", "滚"]):
                npc.update_relationship(-10, "粗鲁的对话")

        # 记录交互记忆
        npc.add_memory(
            f"玩家对我进行了{action_type}：'{input_text[:50]}...'",
            0.6,
            emotion,
            ["玩家"]
        )

    def _generate_scene_description(self) -> str:
        """生成场景描述"""
        locations = {
            "起始地点": "你站在一座古老城镇的中央广场，四周是石砌的建筑，远处传来铁匠铺的敲打声。",
            "酒馆": "昏暗的酒馆里弥漫着麦芽酒的香气，几个醉汉趴在桌上，角落里有人在低声交谈。",
            "王城": "金碧辉煌的王城大厅，卫兵们身着闪亮的铠甲，国王高坐在象牙王座上。",
            "森林": "茂密的森林中阳光透过树叶洒下斑驳光影，远处传来不知名的野兽低吼。",
            "地下城": "潮湿的地下城墙壁上爬满苔藓，火把的光芒在黑暗中摇曳，空气中弥漫着腐朽的气息。"
        }

        return locations.get(self.world.current_location, "未知的地点...")

    def _generate_choices(self, scene: str, npc_responses: Dict) -> List[Dict]:
        """生成动态选项"""
        choices = []

        # 基础交互选项
        choices.append({
            "id": "explore",
            "text": "仔细调查周围环境",
            "type": "investigation",
            "consequence_hint": "可能发现隐藏线索"
        })

        # 基于NPC的选项
        for npc_name in npc_responses.keys():
            npc = self.npcs[npc_name]
            if npc.relationship_with_player == RelationshipLevel.HOSTILE:
                choices.append({
                    "id": f"fight_{npc_name}",
                    "text": f"与{npc_name}战斗",
                    "type": "combat",
                    "consequence_hint": "可能引发严重后果"
                })
            else:
                choices.append({
                    "id": f"talk_{npc_name}",
                    "text": f"继续与{npc_name}交谈",
                    "type": "dialogue",
                    "consequence_hint": "可能获得重要信息"
                })

        # 移动选项
        locations = ["酒馆", "王城", "森林", "地下城"]
        for loc in locations:
            if loc != self.world.current_location:
                choices.append({
                    "id": f"move_{loc}",
                    "text": f"前往{loc}",
                    "type": "movement",
                    "consequence_hint": "改变当前场景"
                })

        return choices[:6]  # 限制选项数量

    def _check_plot_points(self, input_text: str, npc_responses: Dict) -> None:
        """检查是否触发关键剧情节点"""
        triggers = {
            "龙": "发现龙族遗迹的剧情线",
            "背叛": "信任危机剧情线",
            "宝藏": "寻宝剧情线开启",
            "国王": "王权阴谋剧情线",
            "魔法": "古代魔法觉醒剧情线"
        }

        for keyword, plot in triggers.items():
            if keyword in input_text and plot not in self.plot_points:
                self.plot_points.append(plot)
                print(f"\n🎭 【关键剧情触发】{plot}")

                # 记录关键节点
                self.story_history.append({
                    "type": "plot_point",
                    "plot": plot,
                    "trigger": keyword,
                    "timestamp": datetime.now().isoformat()
                })

    def make_choice(self, choice_id: str) -> Dict[str, Any]:
        """处理玩家选择"""
        self.choice_history.append({
            "choice_id": choice_id,
            "timestamp": datetime.now().isoformat()
        })

        # 解析选择
        if choice_id.startswith("move_"):
            new_location = choice_id.replace("move_", "")
            self.world.current_location = new_location
            return self.process_player_input(f"前往{new_location}")

        elif choice_id.startswith("talk_"):
            npc_name = choice_id.replace("talk_", "")
            return self.process_player_input(f"与{npc_name}交谈")

        elif choice_id.startswith("fight_"):
            npc_name = choice_id.replace("fight_", "")
            return self.process_player_input(f"攻击{npc_name}")

        elif choice_id == "explore":
            return self.process_player_input("调查周围环境")

        return self.process_player_input("继续探索")

    def get_story_summary(self) -> str:
        """获取故事摘要"""
        summary = f"""
=== 故事摘要 ===
总交互轮数：{len(self.story_history)}
关键剧情节点：{len(self.plot_points)}
已触发剧情：{', '.join(self.plot_points) if self.plot_points else '无'}

=== NPC状态 ===
"""
        for name, npc in self.npcs.items():
            summary += f"\n{name}（{npc.role}）"
            summary += f"\n  关系：{npc.relationship_with_player.name}（{npc.relationship_score:.0f}/100）"
            summary += f"\n  情感：{npc.emotional_state.primary_emotion.value}（强度：{npc.emotional_state.intensity:.1f}）"
            summary += f"\n  记忆数：{len(npc.memories)}"

        return summary

    def save_game(self, filename: str) -> None:
        """保存游戏状态"""
        save_data = {
            "world_setting": self.world.setting if self.world else "",
            "current_location": self.world.current_location if self.world else "",
            "story_history": self.story_history,
            "plot_points": self.plot_points,
            "choice_history": self.choice_history,
            "npcs": {name: npc.to_dict() for name, npc in self.npcs.items()},
            "established_facts": self.world.established_facts if self.world else []
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)
        print(f"游戏已保存至：{filename}")

    def load_game(self, filename: str) -> None:
        """加载游戏状态"""
        with open(filename, 'r', encoding='utf-8') as f:
            save_data = json.load(f)

        self.initialize_world(save_data["world_setting"])
        self.world.current_location = save_data["current_location"]
        self.story_history = save_data["story_history"]
        self.plot_points = save_data["plot_points"]
        self.choice_history = save_data["choice_history"]
        self.world.established_facts = save_data.get("established_facts", [])

        print(f"游戏已从 {filename} 加载")


# ==================== 演示与测试 ====================

def demo():
    """演示交互式叙事引擎"""
    print("=" * 60)
    print("🎮 AI驱动的交互式叙事游戏引擎 v1.0")
    print("=" * 60)

    # 初始化引擎
    engine = NarrativeEngine()

    # 设置世界观
    engine.initialize_world(
        "艾瑟兰大陆 - 一个魔法与科技共存的奇幻世界，龙族已灭绝三百年，"
        "但古老的预言暗示它们即将归来。大陆由七个城邦组成，王城掌握着古代魔法的秘密。"
    )

    # 添加世界观规则
    engine.add_world_rule(
        "魔法体系",
        "所有魔法都需要消耗魔力，无法无限施法",
        ["魔法需要消耗魔力", "施法者有魔力上限", "高级魔法需要吟唱"]
    )
    engine.add_world_rule(
        "社会结构",
        "王城禁止平民进入，除非持有特许令",
        ["平民不得进入王城", "卫兵有权驱逐无许可者", "贵族享有特权"]
    )
    engine.add_world_rule(
        "历史事实",
        "龙族在三百年前的大战中灭绝",
        ["龙已灭绝", "不存在活着的龙", "龙蛋是稀有文物"]
    )

    # 创建NPC
    merchant = engine.create_npc(
        name="老格雷",
        role="商人",
        personality=["精明", "谨慎", "健谈"],
        background="在王城经商二十年的老商人，知道许多秘密",
        knowledge=["王城地下有秘密通道", "最近魔力波动异常", "黑市上出现了龙鳞"],
        goals=["赚取利润", "收集稀有物品", "保护自己的秘密"]
    )

    guard = engine.create_npc(
        name="铁壁罗兰",
        role="守卫",
        personality=["忠诚", "严厉", "正直"],
        background="王城禁卫军队长，世代效忠王室",
        knowledge=["王城防御部署", "最近有间谍活动", "国王身体不适"],
        goals=["保卫王城", "揪出间谍", "维护秩序"]
    )

    scholar = engine.create_npc(
        name="星眼艾拉",
        role="学者",
        personality=["好奇", "博学", "神秘"],
        background="研究古代魔法的学者，似乎知道龙族灭绝的真相",
        knowledge=["古代龙语", "魔力潮汐周期", "预言的内容"],
        goals=["解开龙族灭绝之谜", "找到古代魔法书", "阻止预言实现"]
    )

    print("\n" + "=" * 60)
    print("📖 故事开始")
    print("=" * 60)

    # 初始场景
    result = engine.process_player_input("环顾四周")
    print(f"\n{result['scene_description']}")

    # 演示交互循环
    demo_inputs = [
        "老格雷，听说最近有什么新鲜事？",
        "铁壁罗兰，我想进入王城",
        "星眼艾拉，你知道龙族的事情吗？",
        "攻击铁壁罗兰",
        "老格雷，我给你一些金币，告诉我秘密通道的事",
        "星眼艾拉，预言说了什么？"
    ]

    for i, user_input in enumerate(demo_inputs, 1):
        print(f"\n{'='*60}")
        print(f"🎭 第{i}轮交互")
        print(f"玩家输入：{user_input}")
        print(f"{'='*60}")

        result = engine.process_player_input(user_input)

        # 显示NPC回复
        for npc_name, response in result['npc_responses'].items():
            print(f"\n{response}")

        # 显示选项
        print(f"\n💭 可选行动：")
        for choice in result['choices'][:4]:
            print(f"  [{choice['id']}] {choice['text']} ({choice['consequence_hint']})")

    # 显示故事摘要
    print("\n" + "=" * 60)
    print(engine.get_story_summary())

    # 保存游戏
    engine.save_game("save_game.json")

    print("\n" + "=" * 60)
    print("✅ 演示完成！")
    print("=" * 60)

    return engine


if __name__ == "__main__":
    engine = demo()
