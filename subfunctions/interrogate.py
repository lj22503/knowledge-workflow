#!/usr/bin/env python3
"""
Interrogate Function - 拷问功能

对笔记中的核心观点发起苏格拉底式追问链
对应 AI 专属大脑八大功能 #4 "拷问：帮你把想法想透"
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import re


class InterrogateFunction:
    """拷问功能实现"""
    
    def __init__(self, config: dict):
        self.config = config
        self.base_path = Path(config.get("base_path", "~/kb")).expanduser()
        self.output_path = self.base_path / "outputs" / "interrogations"
        self.output_path.mkdir(parents=True, exist_ok=True)
    
    def execute(self, 
                source: str,
                source_type: str = "file",
                max_depth: int = 5,
                include_actions: bool = True) -> Dict[str, Any]:
        """
        执行拷问功能
        
        Args:
            source: 文件路径 或 文本内容
            source_type: "file" 或 "text"
            max_depth: 最大追问深度
            include_actions: 是否包含行动方案追问
        
        Returns:
            拷问结果
        """
        # 读取或处理源内容
        if source_type == "file":
            source_path = Path(source).expanduser()
            if not source_path.exists():
                return {
                    "status": "error",
                    "message": f"文件不存在：{source}",
                    "timestamp": datetime.now().isoformat()
                }
            
            try:
                content = source_path.read_text(encoding='utf-8')
                source_name = source_path.name
            except Exception as e:
                return {
                    "status": "error",
                    "message": f"读取文件失败：{e}",
                    "timestamp": datetime.now().isoformat()
                }
        else:
            content = source
            source_name = "文本输入"
        
        # 提取核心观点
        core_claims = self._extract_core_claims(content)
        
        if not core_claims:
            return {
                "status": "warning",
                "message": "未找到明确的核心观点",
                "source": source_name,
                "timestamp": datetime.now().isoformat()
            }
        
        # 对每个核心观点进行追问
        interrogations = []
        for i, claim in enumerate(core_claims[:3]):  # 最多处理前3个观点
            interrogation = self._interrogate_claim(claim, max_depth, include_actions)
            interrogations.append({
                "claim_index": i + 1,
                "original_claim": claim,
                "interrogation": interrogation,
                "depth_reached": len(interrogation["questions"]),
                "assumptions_found": len(interrogation["assumptions"]),
                "actions_generated": len(interrogation["actions"]) if include_actions else 0
            })
        
        # 生成追问记录
        interrogation_record = self._generate_interrogation_record(
            content, source_name, interrogations, max_depth
        )
        
        # 保存记录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        record_filename = f"interrogation_{timestamp}.md"
        record_file = self.output_path / record_filename
        
        try:
            record_file.write_text(interrogation_record, encoding='utf-8')
        except Exception as e:
            return {
                "status": "error",
                "message": f"保存追问记录失败：{e}",
                "timestamp": datetime.now().isoformat()
            }
        
        return {
            "status": "success",
            "source": source_name,
            "source_type": source_type,
            "core_claims_found": len(core_claims),
            "interrogations_performed": len(interrogations),
            "total_questions": sum(len(i["interrogation"]["questions"]) for i in interrogations),
            "record_path": str(record_file),
            "interrogations_summary": [
                {
                    "claim": i["original_claim"][:100] + ("..." if len(i["original_claim"]) > 100 else ""),
                    "depth": i["depth_reached"],
                    "assumptions": i["assumptions_found"],
                    "actions": i["actions_generated"]
                }
                for i in interrogations
            ],
            "timestamp": datetime.now().isoformat()
        }
    
    def _extract_core_claims(self, content: str) -> List[str]:
        """从内容中提取核心观点"""
        # 清理内容
        clean_content = self._clean_content(content)
        
        # 观点提取模式
        claim_patterns = [
            # 明确的主张
            r'([^。！？]*?(?:我认为|我觉得|我的观点是|在我看来|据我观察|我发现|我意识到)[^。！？]*[。！？])',
            # 建议/推荐
            r'([^。！？]*?(?:应该|必须|需要|应当|建议|推荐|最好)[^。！？]*[。！？])',
            # 结论/判断
            r'([^。！？]*?(?:因此|所以|由此可见|综上所述|总之|结论是)[^。！？]*[。！？])',
            # 因果陈述
            r'([^。！？]*?(?:因为|由于|导致|造成|使得)[^。！？]*[。！？])',
            # 比较陈述
            r'([^。！？]*?(?:比|不如|优于|胜过|类似|不同于)[^。！？]*[。！？])',
        ]
        
        claims = []
        for pattern in claim_patterns:
            matches = re.findall(pattern, clean_content)
            for match in matches:
                match = match.strip()
                if len(match) > 10 and match not in claims:
                    claims.append(match)
        
        # 如果没有找到明确观点，尝试提取较长的句子
        if not claims:
            sentences = re.split(r'[。！？；;]', clean_content)
            for sentence in sentences:
                sentence = sentence.strip()
                if len(sentence) > 30 and len(sentence) < 200:
                    claims.append(sentence)
                    if len(claims) >= 5:
                        break
        
        return claims[:10]  # 最多返回10个
    
    def _clean_content(self, content: str) -> str:
        """清理内容"""
        # 移除 YAML Front Matter
        yaml_pattern = r'^---\s*\n.*?\n---\s*\n'
        content = re.sub(yaml_pattern, '', content, flags=re.DOTALL | re.MULTILINE)
        
        # 移除代码块
        code_pattern = r'```.*?```'
        content = re.sub(code_pattern, '', content, flags=re.DOTALL)
        
        # 移除行内代码
        inline_code_pattern = r'`[^`]+`'
        content = re.sub(inline_code_pattern, '', content)
        
        # 移除 Markdown 链接但保留文本
        link_pattern = r'\[([^\]]+)\]\([^)]+\)'
        content = re.sub(link_pattern, r'\1', content)
        
        return content.strip()
    
    def _interrogate_claim(self, claim: str, max_depth: int, include_actions: bool) -> Dict[str, Any]:
        """对一个核心观点进行追问"""
        questions = []
        answers = []
        assumptions = []
        actions = []
        
        # 第一层：前提假设
        q1 = "这个观点成立的前提假设是什么？"
        a1 = self._generate_assumptions(claim)
        questions.append(q1)
        answers.append(a1)
        assumptions.extend(a1.split('\n'))
        
        # 第二层：反例/例外
        if max_depth >= 2:
            q2 = "在什么情况下这个观点可能不成立？有哪些例外或反例？"
            a2 = self._generate_counterexamples(claim)
            questions.append(q2)
            answers.append(a2)
        
        # 第三层：替代解释
        if max_depth >= 3:
            q3 = "如果前提不成立，还有什么替代解释或可能性？"
            a3 = self._generate_alternatives(claim)
            questions.append(q3)
            answers.append(a3)
        
        # 第四层：起源追溯
        if max_depth >= 4:
            q4 = "这个想法最早是什么触发的？它的发展演变过程是怎样的？"
            a4 = self._generate_origin(claim)
            questions.append(q4)
            answers.append(a4)
        
        # 第五层：时间检验
        if max_depth >= 5:
            q5 = "三个月/一年后回头看，这个观点还成立吗？可能会有什么变化？"
            a5 = self._generate_temporal_check(claim)
            questions.append(q5)
            answers.append(a5)
        
        # 行动方案（如果包含）
        if include_actions:
            q_action = "落实到行动上，明天/本周可以做什么具体的事情来验证或应用这个观点？"
            a_action = self._generate_actions(claim)
            questions.append(q_action)
            answers.append(a_action)
            actions.extend(a_action.split('\n'))
        
        return {
            "questions": questions,
            "answers": answers,
            "assumptions": [a for a in assumptions if a.strip()],
            "actions": [a for a in actions if a.strip()],
            "depth": len(questions)
        }
    
    def _generate_assumptions(self, claim: str) -> str:
        """生成前提假设"""
        assumption_templates = [
            "这个观点假设了：{assumption}。",
            "隐含的前提包括：{assumption}。",
            "要接受这个观点，需要先相信：{assumption}。",
            "背后的预设是：{assumption}。"
        ]
        
        # 分析观点类型，生成相应的假设
        assumptions = []
        
        # 检查是否包含比较
        if any(word in claim for word in ["比", "优于", "胜过", "不如", "更好", "更差"]):
            assumptions.append("存在一个明确的比较标准和评价体系")
            assumptions.append("比较的对象具有可比性")
        
        # 检查是否包含因果
        if any(word in claim for word in ["因为", "由于", "导致", "造成", "使得"]):
            assumptions.append("因果关系是真实存在的，而非巧合")
            assumptions.append("没有其他隐藏的干扰因素")
        
        # 检查是否包含建议
        if any(word in claim for word in ["应该", "必须", "需要", "应当", "建议"]):
            assumptions.append("当前状态存在改进空间")
            assumptions.append("建议的方案是可行的")
            assumptions.append("建议的目标是值得追求的")
        
        # 检查是否包含判断
        if any(word in claim for word in ["重要", "关键", "必要", "核心", "本质"]):
            assumptions.append("存在一个明确的优先级或价值判断标准")
        
        # 通用假设
        assumptions.append("相关信息的准确性和完整性")
        assumptions.append("当前的环境和条件保持相对稳定")
        assumptions.append("人的理性和判断能力")
        
        # 格式化输出
        if assumptions:
            template = assumption_templates[hash(claim) % len(assumption_templates)]
            assumption_list = "、".join(assumptions[:3])
            return template.format(assumption=assumption_list)
        else:
            return "这个观点可能基于一些未明确说明的基本信念或价值观。"
    
    def _generate_counterexamples(self, claim: str) -> str:
        """生成反例或例外情况"""
        counter_templates = [
            "在以下情况下可能不成立：{example}。",
            "例外情况包括：{example}。",
            "当遇到{example}时，这个观点可能需要调整。",
            "反例：{example}。"
        ]
        
        # 根据观点类型生成反例
        examples = []
        
        # 绝对性表述的反例
        if any(word in claim for word in ["所有", "总是", "从不", "绝对", "必然"]):
            examples.append("存在极端或特殊情况")
            examples.append("随着时间推移条件发生变化")
            examples.append("不同文化或背景下的差异")
        
        # 因果关系的反例
        if any(word in claim for word in ["因为", "由于", "导致"]):
            examples.append("相关性不等于因果性")
            examples.append("存在第三变量影响")
            examples.append("因果方向可能相反")
        
        # 建议类观点的反例
        if any(word in claim for word in ["应该", "必须", "需要"]):
            examples.append("资源或条件限制")
            examples.append("不同人的具体情况不同")
            examples.append("存在更好的替代方案")
        
        # 通用反例
        examples.append("信息不完整或存在偏差")
        examples.append("个人偏见或认知局限")
        examples.append("环境因素的意外变化")
        
        if examples:
            template = counter_templates[hash(claim) % len(counter_templates)]
            example_list = "、".join(examples[:3])
            return template.format(example=example_list)
        else:
            return "这个观点可能在某些边界条件下需要重新审视。"
    
    def _generate_alternatives(self, claim: str) -> str:
        """生成替代解释或可能性"""
        alternative_templates = [
            "另一种可能性是：{alternative}。",
            "也可以从不同角度解释：{alternative}。",
            "如果换个前提，可能会得出：{alternative}。",
            "替代观点：{alternative}。"
        ]
        
        alternatives = []
        
        # 生成相反的视角
        if "应该" in claim:
            alternatives.append("也许不应该这样做，而是...")
        if "重要" in claim:
            alternatives.append("可能还有其他更重要的方面")
        if "因为" in claim:
            alternatives.append("可能不是这个原因，而是其他因素")
        
        # 生成不同角度的解释
        alternatives.append("从更宏观/微观的视角看")
        alternatives.append("考虑长期/短期的影响")
        alternatives.append("从不同利益相关者的角度")
        
        if alternatives:
            template = alternative_templates[hash(claim) % len(alternative_templates)]
            alternative_list = "、".join(alternatives[:3])
            return template.format(alternative=alternative_list)
        else:
            return "这个观点可能有多种合理的解释方式。"
    
    def _generate_origin(self, claim: str) -> str:
        """生成想法起源分析"""
        origin_templates = [
            "这个想法可能源于：{origin}。",
            "触发因素可能包括：{origin}。",
            "最初的灵感可能来自：{origin}。",
            "发展过程可能是：{origin}。"
        ]
        
        origins = []
        
        # 分析观点内容，推测起源
        if any(word in claim for word in ["学习", "教育", "知识"]):
            origins.append("学习经历或阅读")
        if any(word in claim for word in ["工作", "职业", "项目"]):
            origins.append("工作实践或项目经验")
        if any(word in claim for word in ["生活", "日常", "习惯"]):
            origins.append("日常生活观察")
        if any(word in claim for word in ["问题", "困难", "挑战"]):
            origins.append("解决问题的过程")
        if any(word in claim for word in ["成功", "失败", "经验"]):
            origins.append("成功或失败的经验总结")
        
        # 通用起源
        origins.append("与他人的交流或讨论")
        origins.append("对现有知识的反思和整合")
        origins.append("对新信息的吸收和消化")
        
        if origins:
            template = origin_templates[hash(claim) % len(origin_templates)]
            origin_list = "、".join(origins[:3])
            return template.format(origin=origin_list)
        else:
            return "这个想法可能是在长期的思考和积累中逐渐形成的。"
    
    def _generate_temporal_check(self, claim: str) -> str:
        """生成时间检验分析"""
        temporal_templates = [
            "随着时间推移，可能会：{change}。",
            "未来可能的变化：{change}。",
            "长期来看：{change}。",
            "时间检验的结果可能是：{change}。"
        ]
        
        changes = []
        
        # 分析观点的时效性
        if any(word in claim for word in ["现在", "当前", "目前"]):
            changes.append("随着环境变化，观点可能需要更新")
        if any(word in claim for word in ["技术", "工具", "方法"]):
            changes.append("技术进步可能改变前提条件")
        if any(word in claim for word in ["趋势", "发展", "未来"]):
            changes.append("趋势本身可能发生变化")
        
        # 通用时间影响
        changes.append("更多信息和数据的积累")
        changes.append("个人经验和认知的深化")
        changes.append("社会环境和价值观的变化")
        
        if changes:
            template = temporal_templates[hash(claim) % len(temporal_templates)]
            change_list = "、".join(changes[:3])
            return template.format(change=change_list)
        else:
            return "这个观点可能需要定期回顾和验证。"
    
    def _generate_actions(self, claim: str) -> str:
        """生成行动方案"""
        action_templates = [
            "可以尝试的行动：{action}。",
            "具体实施步骤：{action}。",
            "验证这个观点的方法：{action}。",
            "应用建议：{action}。"
        ]
        
        actions = []
        
        # 根据观点类型生成行动
        if any(word in claim for word in ["学习", "知识", "理解"]):
            actions.append("找相关书籍或资料深入学习")
            actions.append("与专业人士讨论验证")
            actions.append("尝试教授或解释给别人听")
        
        if any(word in claim for word in ["工作", "项目", "任务"]):
            actions.append("在小范围或低风险场景中试点")
            actions.append("制定具体的实施计划")
            actions.append("设置明确的成功指标")
        
        if any(word in claim for word in ["习惯", "行为", "实践"]):
            actions.append("设定一个21天挑战")
            actions.append("记录实施过程和效果")
            actions.append("寻找 accountability partner（责任伙伴）")
        
        # 通用行动
        actions.append("写下更详细的思考笔记")
        actions.append("寻找支持或反对这个观点的证据")
        actions.append("与持有不同观点的人交流")
        
        if actions:
            template = action_templates[hash(claim) % len(action_templates)]
            action_list = "、".join(actions[:3])
            return template.format(action=action_list)
        else:
            return "可以通过实践和反思来进一步验证这个观点。"
    
    def _generate_interrogation_record(self, 
                                     original_content: str, 
                                     source_name: str, 
                                     interrogations: List[Dict],
                                     max_depth: int) -> str:
        """生成完整的追问记录"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        record = f"""# 🔍 苏格拉底式追问记录

**来源文件**：{source_name}  
**追问时间**：{timestamp}  
**追问深度**：{max_depth} 层  
**核心观点数**：{len(interrogations)}

---

## 📄 原始内容摘要

{self._summarize_content(original_content, 500)}

---

## 💡 追问分析
"""

        # 添加每个观点的追问记录
        for i, interrogation in enumerate(interrogations):
            record += f"\n### 观点 {i+1}: {interrogation['original_claim'][:100]}..."
            record += f"\n\n**原始观点**：{interrogation['original_claim']}\n"
            
            # 添加追问对话
            record += "\n**追问对话**：\n\n"
            qa_pairs = zip(interrogation["interrogation"]["questions"], 
                          interrogation["interrogation"]["answers"])
            
            for j, (question, answer) in enumerate(qa_pairs, 1):
                record += f"**Q{j}**. {question}\n\n"
                record += f"**A{j}**. {answer}\n\n"
            
            # 添加前提假设
            if interrogation["interrogation"]["assumptions"]:
                record += "**发现的前提假设**：\n\n"
                for assumption in interrogation["interrogation"]["assumptions"][:5]:
                    record += f"- {assumption}\n"
                record += "\n"
            
            # 添加行动方案
            if interrogation["interrogation"]["actions"]:
                record += "**生成的行动方案**：\n\n"
                for action in interrogation["interrogation"]["actions"][:5]:
                    record += f"- {action}\n"
                record += "\n"
            
            record += "---\n"
        
        # 添加总结
        total_questions = sum(len(i["interrogation"]["questions"]) for i in interrogations)
        total_assumptions = sum(len(i["interrogation"]["assumptions"]) for i in interrogations)
        total_actions = sum(len(i["interrogation"]["actions"]) for i in interrogations)
        
        record += f"""
## 📊 追问统计

- **总提问数**：{total_questions}
- **发现的前提假设**：{total_assumptions}
- **生成的行动方案**：{total_actions}
- **平均追问深度**：{sum(i['depth_reached'] for i in interrogations) / len(interrogations):.1f}

## 🎯 追问收获

通过苏格拉底式追问，我们对原始观点进行了深度剖析：

1. **澄清了前提假设**：明确了观点成立的基础条件
2. **考虑了反例例外**：识别了观点的边界和局限性  
3. **探索了替代解释**：拓展了思考的维度和可能性
4. **追溯了想法起源**：理解了观点的形成过程
5. **进行了时间检验**：评估了观点的长期有效性
6. **制定了行动方案**：将思考转化为具体行动

## 💭 后续建议

1. **验证前提假设**：通过实践或研究验证发现的前提条件
2. **测试边界情况**：在反例场景中测试观点的适用性
3. **实施行动方案**：选择1-2个行动方案立即开始执行
4. **定期回顾更新**：设定时间点重新审视这些观点

---

> 追问记录生成时间：{timestamp}  
> 生成工具：Interrogate Function (AI专属大脑 #4 "拷问：帮你把想法想透")
"""
        
        return record
    
    def _summarize_content(self, content: str, max_length: int = 500) -> str:
        """摘要内容"""
        clean_content = self._clean_content(content)
        
        if len(clean_content) <= max_length:
            return clean_content
        
        # 取前N个字符，尽量在句子边界截断
        sentences = re.split(r'[。！？；;]', clean_content)
        summary = ""
        for sentence in sentences:
            if len(summary) + len(sentence) <= max_length:
                if sentence.strip():
                    summary += sentence.strip() + "。"
            else:
                break
        
        if not summary:
            summary = clean_content[:max_length] + "..."
        
        return summary


if __name__ == "__main__":
    # 测试代码
    config = {
        "base_path": "~/kb"
    }
    
    interrogate = InterrogateFunction(config)
    
    # 测试用示例文本
    test_claim = "我认为每天坚持写日记对个人成长非常重要。"
    result = interrogate.execute(test_claim, source_type="text", max_depth=5)
    print(json.dumps(result, indent=2, ensure_ascii=False))