"""
StoryForge Agent - 多 Agent 协作的故事宇宙生成器
核心逻辑：
1. WorldAgent   - 解析用户设定，补全世界观和角色矩阵
2. PlotAgent    - 生成主线节拍点及分支位置
3. SceneAgent   - 逐场景生成内容，每3步做一次回溯一致性检查
4. ConsistencyAgent - 最终全本扫描，输出修正建议
"""

import os
import json
from typing import List, Dict, Any
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# ----------------------------- Agent 基类 -----------------------------
class Agent:
    def __init__(self, name: str, system_prompt: str):
        self.name = name
        self.system_prompt = system_prompt

    def call_llm(self, user_message: str, temperature: float = 0.7) -> str:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",  # 可改为 gpt-4
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_message}
            ],
            temperature=temperature,
        )
        return response.choices[0].message.content

# ----------------------------- 1. 世界观/角色 Agent -----------------------------
class WorldAgent(Agent):
    def __init__(self):
        super().__init__(
            name="WorldAgent",
            system_prompt="""你是一个世界构建专家。根据用户简单的故事设定，输出JSON格式的世界观和角色信息。
必须包含以下字段：
{
  "world": {"name": "世界名称", "tech_level": "科技水平", "magic_rules": "魔法/特殊规则", "key_locations": ["地点1", "地点2"]},
  "characters": [
    {"name": "角色名", "personality": "性格特征", "goal": "核心目标", "relationship": "与其他角色的关系"}
  ]
}
不要输出其他解释。"""
        )

    def build(self, user_idea: str) -> Dict[str, Any]:
        print(f"[{self.name}] 正在解析设定并补全世界观...")
        raw = self.call_llm(user_idea, temperature=0.6)
        try:
            return json.loads(raw)
        except:
            # 兼容非严格 JSON 情况
            return {"world": {}, "characters": []}

# ----------------------------- 2. 主线结构 Agent -----------------------------
class PlotAgent(Agent):
    def __init__(self):
        super().__init__(
            name="PlotAgent",
            system_prompt="""你是一个故事结构专家。基于世界观和角色，输出一个三幕式主线节拍及分支点。
输出JSON格式：
{
  "logline": "一句话故事梗概",
  "beats": ["开场", "激励事件", "发展", "危机", "高潮", "结局"],
  "branch_points": [
    {"position": "第一幕结尾", "options": ["选择A", "选择B"]},
    {"position": "第二幕中段", "options": ["选择C", "选择D"]}
  ]
}"""
        )

    def design(self, world_data: Dict) -> Dict[str, Any]:
        print(f"[{self.name}] 正在设计故事结构...")
        prompt = json.dumps(world_data, ensure_ascii=False)
        raw = self.call_llm(prompt, temperature=0.7)
        return json.loads(raw)

# ----------------------------- 3. 情节生成 Agent（含回溯检查） -----------------------------
class SceneAgent(Agent):
    def __init__(self, consistency_checker):
        super().__init__(
            name="SceneAgent",
            system_prompt="""你是一个叙事作者。根据给定的节拍、角色和前一场景摘要，写出下一幕的具体场景内容。
要求：文笔生动，对话自然，输出纯文本剧本（不包含JSON）。长度约200字。"""
        )
        self.consistency_checker = consistency_checker
        self.generated_scenes = []   # 存储已生成的场景
        self.character_matrix = None

    def set_character_matrix(self, matrix: Dict):
        self.character_matrix = matrix

    def generate_scene(self, beat: str, branch_context: str = "", previous_summary: str = "") -> str:
        user_prompt = f"""
节拍：{beat}
分支选择：{branch_context if branch_context else '无分支，按主线推进'}
上一场景摘要：{previous_summary if previous_summary else '这是第一个场景'}
角色矩阵：{json.dumps(self.character_matrix, ensure_ascii=False)}
请生成当前场景的具体内容：
"""
        scene = self.call_llm(user_prompt, temperature=0.8)
        self.generated_scenes.append({"beat": beat, "content": scene})

        # 每3个场景做一次回溯一致性检查
        if len(self.generated_scenes) % 3 == 0:
            print(f"    [回溯检查] 第{len(self.generated_scenes)}个场景后，启动一致性校验...")
            issues = self.consistency_checker.check(self.generated_scenes, self.character_matrix)
            if issues:
                print(f"    发现 {len(issues)} 个潜在冲突，将尝试自动修正...")
                # 简单修正：重新生成最后一个场景
                scene = self.call_llm(f"以下场景存在逻辑冲突：{issues}。请重新生成该场景，确保与角色矩阵一致。\n原场景：{scene}", temperature=0.9)
                self.generated_scenes[-1]["content"] = scene
        return scene

# ----------------------------- 4. 一致性校验 Agent -----------------------------
class ConsistencyAgent(Agent):
    def __init__(self):
        super().__init__(
            name="ConsistencyAgent",
            system_prompt="""你是一个逻辑校对专家。检查故事场景列表是否与角色矩阵冲突。
输出JSON数组，每个元素格式：{{"issue": "冲突描述", "suggestion": "修正建议"}}
如果没有冲突，输出空数组 []。"""
        )

    def check(self, scenes: List[Dict], character_matrix: Dict) -> List[Dict]:
        print(f"    [{self.name}] 正在进行一致性扫描...")
        prompt = f"角色矩阵：{json.dumps(character_matrix, ensure_ascii=False)}\n\n场景列表：{json.dumps(scenes, ensure_ascii=False)}\n请输出冲突列表："
        raw = self.call_llm(prompt, temperature=0.2)
        try:
            return json.loads(raw)
        except:
            return []

    def final_audit(self, full_story: str, character_matrix: Dict) -> str:
        print(f"[{self.name}] 执行最终全本审计...")
        prompt = f"角色矩阵：{json.dumps(character_matrix, ensure_ascii=False)}\n\n完整故事：{full_story}\n请输出JSON格式的冲突列表及修正建议。"
        raw = self.call_llm(prompt, temperature=0.3)
        return raw

# ----------------------------- 主控制器（长链推理） -----------------------------
class StoryForgeDirector:
    def __init__(self):
        self.consistency_agent = ConsistencyAgent()
        self.world_agent = WorldAgent()
        self.plot_agent = PlotAgent()
        self.scene_agent = SceneAgent(self.consistency_agent)

    def generate_story(self, user_idea: str) -> str:
        print("\n" + "="*50)
        print("✨ StoryForge Agent 启动 | 多 Agent 长链推理开始")
        print("="*50 + "\n")

        # Step 1: 世界构建
        world_data = self.world_agent.build(user_idea)
        print(f"🌍 世界观生成完成：{world_data.get('world', {}).get('name', '未知世界')}")
        
        # Step 2: 结构设计
        plot_data = self.plot_agent.design(world_data)
        print(f"📖 故事梗概：{plot_data.get('logline', '无')}")
        print(f"🔀 分支节点数量：{len(plot_data.get('branch_points', []))}")
        
        # 设置角色矩阵供 SceneAgent 使用
        self.scene_agent.set_character_matrix(world_data.get("characters", []))
        
        # Step 3: 逐场景生成（长链推理）
        beats = plot_data.get("beats", ["开场", "发展", "结局"])
        print("\n✍️ 开始逐节拍生成场景...")
        full_scenes = []
        previous_summary = ""
        for idx, beat in enumerate(beats):
            print(f"  生成场景 {idx+1}/{len(beats)} : {beat}")
            # 模拟分支选择（简化起见，取第一个分支选项）
            branch_context = ""
            if idx < len(plot_data.get("branch_points", [])):
                branch = plot_data["branch_points"][idx]
                branch_context = f"触发分支：{branch['options'][0]}"
            scene = self.scene_agent.generate_scene(beat, branch_context, previous_summary)
            full_scenes.append(f"【{beat}】\n{scene}")
            previous_summary = scene[-150:]  # 保留最后150字作为摘要
        
        # Step 4: 最终一致性审计
        full_story = "\n\n".join(full_scenes)
        audit_result = self.consistency_agent.final_audit(full_story, world_data.get("characters", []))
        
        print("\n" + "="*50)
        print("✅ 多 Agent 协作完成，输出最终剧本")
        print("="*50 + "\n")
        
        # 追加审计报告
        final_output = full_story + "\n\n---\n【一致性审计报告】\n" + audit_result
        return final_output

# ----------------------------- 命令行入口 -----------------------------
def main():
    print("""
    ╔═══════════════════════════════════════╗
    ║   StoryForge Agent - AI 故事宇宙生成器 ║
    ║     多 Agent 协作 | 长链推理 | 一致性检查 ║
    ╚═══════════════════════════════════════╝
    """)
    print("💡 提示：请确保已设置环境变量 OPENAI_API_KEY\n")
    idea = input("请输入你的故事设定（例如：'废土世界 + 一个失忆的军用机器人寻找过去的真相'）\n> ")
    if not idea.strip():
        idea = "一个失去记忆的骑士必须在一个魔法逐渐消失的世界中找回他的誓言"
    
    director = StoryForgeDirector()
    story = director.generate_story(idea)
    
    # 保存到文件
    output_file = "generated_story.txt"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(story)
    print(f"📁 故事已保存至 {output_file}")
    print("\n预览前500字：\n")
    print(story[:500] + "......\n")

if __name__ == "__main__":
    main()