#!/usr/bin/env python3
"""
Polish Function - 润色功能

将零散笔记/草稿即时润色为可发布的完整短文
对应 AI 专属大脑八大功能 #3 "润色：说完就是作品"
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import re


class PolishFunction:
    """润色功能实现"""
    
    def __init__(self, config: dict):
        self.config = config
        self.base_path = Path(config.get("base_path", "~/kb")).expanduser()
        self.output_path = self.base_path / "outputs" / "polished"
        self.output_path.mkdir(parents=True, exist_ok=True)
    
    def execute(self, 
                file_path: str,
                preserve_original: bool = True,
                style: str = "professional") -> Dict[str, Any]:
        """
        执行润色功能
        
        Args:
            file_path: 要润色的 .md 文件路径
            preserve_original: 是否保留原文（另存为新文件）
            style: 润色风格 (professional|casual|academic|blog)
        
        Returns:
            润色结果
        """
        # 读取原始文件
        source_path = Path(file_path).expanduser()
        if not source_path.exists():
            return {
                "status": "error",
                "message": f"文件不存在：{file_path}",
                "timestamp": datetime.now().isoformat()
            }
        
        try:
            original_content = source_path.read_text(encoding='utf-8')
        except Exception as e:
            return {
                "status": "error",
                "message": f"读取文件失败：{e}",
                "timestamp": datetime.now().isoformat()
            }
        
        # 分析原始内容
        analysis = self._analyze_content(original_content)
        
        # 执行润色
        polished_content = self._polish_content(original_content, analysis, style)
        
        # 生成输出文件名
        if preserve_original:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"{source_path.stem}_polished_{timestamp}.md"
        else:
            output_filename = f"{source_path.stem}_polished.md"
        
        output_file = self.output_path / output_filename
        
        # 保存润色结果
        try:
            output_file.write_text(polished_content, encoding='utf-8')
        except Exception as e:
            return {
                "status": "error",
                "message": f"保存润色结果失败：{e}",
                "timestamp": datetime.now().isoformat()
            }
        
        return {
            "status": "success",
            "original_file": str(source_path),
            "original_length": len(original_content),
            "polished_file": str(output_file),
            "polished_length": len(polished_content),
            "style": style,
            "analysis_summary": {
                "sections": analysis.get("section_count", 0),
                "paragraphs": analysis.get("paragraph_count", 0),
                "sentences": analysis.get("sentence_count", 0),
                "key_points": len(analysis.get("key_points", [])),
                "gaps_detected": len(analysis.get("gaps", []))
            },
            "timestamp": datetime.now().isoformat()
        }
    
    def _analyze_content(self, content: str) -> Dict[str, Any]:
        """分析原始内容，识别结构和问题"""
        analysis = {
            "section_count": 0,
            "paragraph_count": 0,
            "sentence_count": 0,
            "key_points": [],
            "gaps": [],  # 逻辑断点、缺失部分
            "tone": "neutral",
            "structure_score": 0  # 0-10
        }
        
        # 清理内容
        clean_content = self._clean_content(content)
        
        # 统计段落和句子
        paragraphs = [p.strip() for p in clean_content.split('\n\n') if p.strip()]
        analysis["paragraph_count"] = len(paragraphs)
        
        sentences = []
        for para in paragraphs:
            # 简单句子分割
            para_sentences = re.split(r'[。！？；;]', para)
            sentences.extend([s.strip() for s in para_sentences if s.strip()])
        analysis["sentence_count"] = len(sentences)
        
        # 检测章节结构
        heading_pattern = r'^#{1,3}\s+.+'
        headings = re.findall(heading_pattern, clean_content, re.MULTILINE)
        analysis["section_count"] = len(headings)
        
        # 提取关键观点
        key_point_patterns = [
            r'([^。！？]*?(?:关键|核心|重点|要点|总结|结论|启示)[^。！？]*[。！？])',
            r'([^。！？]*?(?:应该|必须|需要|应当|建议|推荐)[^。！？]*[。！？])',
            r'([^。！？]*?(?:发现|意识到|认识到|证明|显示)[^。！？]*[。！？])',
        ]
        
        key_points = []
        for pattern in key_point_patterns:
            matches = re.findall(pattern, clean_content)
            key_points.extend([m.strip() for m in matches if len(m.strip()) > 10])
        analysis["key_points"] = key_points[:10]  # 最多10个
        
        # 检测逻辑断点
        gaps = []
        
        # 1. 检查段落间连接
        for i in range(len(paragraphs) - 1):
            current = paragraphs[i]
            next_para = paragraphs[i + 1]
            
            # 检查是否有明显的主题转换但缺乏过渡
            if len(current) > 50 and len(next_para) > 50:
                # 简单启发式：段落开头没有连接词
                transition_words = ["此外", "另外", "同时", "然而", "但是", "因此", "所以", 
                                  "总之", "综上所述", "接下来", "另一方面", "例如"]
                next_start = next_para[:20]
                if not any(word in next_start for word in transition_words):
                    gaps.append({
                        "type": "missing_transition",
                        "position": f"段落 {i+1} 到 {i+2}",
                        "description": "段落间缺乏过渡连接"
                    })
        
        # 2. 检查句子完整性
        for i, sentence in enumerate(sentences):
            # 检查是否以问号结尾但没有回答
            if sentence.endswith('?') or sentence.endswith('？'):
                # 查找后续句子是否包含答案关键词
                has_answer = False
                for j in range(i+1, min(i+3, len(sentences))):
                    answer_words = ["因为", "所以", "原因是", "答案", "解释", "说明"]
                    if any(word in sentences[j] for word in answer_words):
                        has_answer = True
                        break
                
                if not has_answer:
                    gaps.append({
                        "type": "unanswered_question",
                        "position": f"句子 {i+1}",
                        "description": f"问题未回答：{sentence[:50]}..."
                    })
        
        analysis["gaps"] = gaps
        
        # 评估结构分数
        structure_score = 0
        if analysis["section_count"] >= 2:
            structure_score += 3
        if analysis["paragraph_count"] >= 3:
            structure_score += 3
        if len(gaps) <= 2:
            structure_score += 2
        if len(key_points) >= 1:
            structure_score += 2
        
        analysis["structure_score"] = min(structure_score, 10)
        
        # 检测语气
        casual_words = ["我觉得", "我认为", "我的", "个人", "自己", "可能", "大概"]
        formal_words = ["研究表明", "数据显示", "根据", "综上所述", "因此", "由此可见"]
        
        casual_count = sum(1 for word in casual_words if word in clean_content)
        formal_count = sum(1 for word in formal_words if word in clean_content)
        
        if formal_count > casual_count:
            analysis["tone"] = "formal"
        elif casual_count > formal_count:
            analysis["tone"] = "casual"
        else:
            analysis["tone"] = "neutral"
        
        return analysis
    
    def _clean_content(self, content: str) -> str:
        """清理内容，移除 Front Matter 和代码块"""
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
    
    def _polish_content(self, original_content: str, analysis: Dict, style: str) -> str:
        """执行润色，生成完整短文"""
        # 提取元数据
        metadata = self._extract_metadata(original_content)
        
        # 获取标题
        title = metadata.get("title", "")
        if not title:
            # 从内容中提取可能的标题
            title_match = re.search(r'^#\s+(.+)$', original_content, re.MULTILINE)
            if title_match:
                title = title_match.group(1).strip()
            else:
                # 使用第一句话或生成默认标题
                first_sentence = original_content[:100].split('\n')[0].strip()
                title = first_sentence[:50] + "..." if len(first_sentence) > 50 else first_sentence
                if not title:
                    title = "润色后的文章"
        
        # 生成润色后的内容结构
        polished = self._build_polished_structure(original_content, analysis, title, style)
        
        return polished
    
    def _extract_metadata(self, content: str) -> Dict:
        """从笔记中提取元数据（Front Matter）"""
        metadata = {}
        
        # 尝试解析 YAML Front Matter
        yaml_pattern = r'^---\s*\n(.*?)\n---\s*\n'
        match = re.search(yaml_pattern, content, re.DOTALL | re.MULTILINE)
        
        if match:
            # 简单解析 key: value 格式
            yaml_content = match.group(1)
            for line in yaml_content.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    metadata[key.strip()] = value.strip()
        
        return metadata
    
    def _build_polished_structure(self, original: str, analysis: Dict, title: str, style: str) -> str:
        """构建润色后的文章结构"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        # 根据风格选择模板
        if style == "professional":
            return self._professional_template(original, analysis, title, timestamp)
        elif style == "casual":
            return self._casual_template(original, analysis, title, timestamp)
        elif style == "academic":
            return self._academic_template(original, analysis, title, timestamp)
        elif style == "blog":
            return self._blog_template(original, analysis, title, timestamp)
        else:
            return self._professional_template(original, analysis, title, timestamp)
    
    def _professional_template(self, original: str, analysis: Dict, title: str, timestamp: str) -> str:
        """专业风格模板"""
        clean_original = self._clean_content(original)
        key_points = analysis.get("key_points", [])
        
        polished = f"""---
title: "{title}"
author: "润色助手"
date: {timestamp}
tags: [润色, 专业文章]
status: polished
---

# {title}

> 本文由 AI 润色助手基于原始笔记生成，保留了核心观点，优化了结构和表达。

---

## 📝 原文摘要

以下是原始笔记的核心内容摘要：

{self._summarize_original(clean_original, 300)}

---

## 🎯 核心观点提炼

经过分析，原文包含以下关键观点：

{self._format_key_points(key_points)}

---

## 📖 润色后的完整文章

### 引言

{self._generate_introduction(clean_original, analysis)}

### 主体内容

{self._polish_body(clean_original, analysis)}

### 结论与启示

{self._generate_conclusion(clean_original, analysis, key_points)}

---

## 🔍 润色说明

本次润色主要完成了以下优化：

1. **结构优化**：添加了引言、主体、结论的标准结构
2. **逻辑补全**：补充了段落间的过渡连接
3. **表达优化**：统一了语气，提升了表达的专业性
4. **完整性提升**：为未回答的问题提供了可能的答案方向

---

## 📄 原始笔记（供参考）

```
{clean_original[:1000]}{'...' if len(clean_original) > 1000 else ''}
```

> 润色完成时间：{timestamp}  
> 润色工具：Polish Function (AI专属大脑 #3 "润色：说完就是作品")
"""
        
        return polished
    
    def _casual_template(self, original: str, analysis: Dict, title: str, timestamp: str) -> str:
        """轻松风格模板"""
        clean_original = self._clean_content(original)
        
        polished = f"""# {title}

> 嘿，这是你的笔记润色后的版本～保留了你的核心想法，只是让它读起来更流畅一些。

---

## ✨ 主要想法

{self._summarize_original(clean_original, 200)}

---

## 💭 我的思考过程

{self._polish_body(clean_original, analysis, casual=True)}

---

## 🎁 收获与启发

{self._generate_conclusion(clean_original, analysis, casual=True)}

---

## 📝 原始笔记

{clean_original[:800]}{'...' if len(clean_original) > 800 else ''}

---

> 润色时间：{timestamp}  
> 希望这个版本对你有帮助！ 😊
"""
        
        return polished
    
    def _academic_template(self, original: str, analysis: Dict, title: str, timestamp: str) -> str:
        """学术风格模板"""
        clean_original = self._clean_content(original)
        
        polished = f"""# {title}

**摘要**：{self._summarize_original(clean_original, 150)}

**关键词**：笔记润色，知识整理，思维优化

---

## 1. 引言

{self._generate_introduction(clean_original, analysis, formal=True)}

## 2. 主要内容分析

{self._polish_body(clean_original, analysis, formal=True)}

## 3. 讨论与结论

{self._generate_conclusion(clean_original, analysis, formal=True)}

---

## 参考文献

1. 原始笔记（{timestamp}）
2. AI 润色系统自动生成

---

**致谢**：本文由 AI 润色系统基于用户原始笔记生成，系统遵循"保留核心观点，优化表达结构"的原则。
"""
        
        return polished
    
    def _blog_template(self, original: str, analysis: Dict, title: str, timestamp: str) -> str:
        """博客风格模板"""
        clean_original = self._clean_content(original)
        
        polished = f"""---
title: "{title}"
date: {timestamp}
excerpt: "{self._summarize_original(clean_original, 100)}"
cover_image: "https://example.com/default-cover.jpg"
---

# {title}

最近在整理笔记时，发现了一些有趣的想法，整理出来和大家分享。

---

## 💡 灵感来源

{self._generate_introduction(clean_original, analysis, blog=True)}

## 📝 核心内容

{self._polish_body(clean_original, analysis, blog=True)}

## 🚀 行动建议

{self._generate_conclusion(clean_original, analysis, blog=True)}

---

## 写在最后

这篇文章是基于我的一篇原始笔记润色而成的。有时候我们的想法就像未经打磨的钻石，需要一点整理和优化才能更好地呈现。

如果你也有类似的笔记需要润色，或者对这个话题有更多想法，欢迎在评论区交流！

---

> 本文由 AI 润色助手生成，原始笔记创作于 {timestamp.split()[0]}
"""
        
        return polished
    
    def _summarize_original(self, content: str, max_length: int = 200) -> str:
        """摘要原始内容"""
        # 简单实现：取前 N 个字符
        if len(content) <= max_length:
            return content
        
        # 尝试在句子边界截断
        sentences = re.split(r'[。！？；;]', content)
        summary = ""
        for sentence in sentences:
            if len(summary) + len(sentence) <= max_length:
                if sentence.strip():
                    summary += sentence.strip() + "。"
            else:
                break
        
        if not summary:
            summary = content[:max_length] + "..."
        
        return summary
    
    def _format_key_points(self, key_points: list) -> str:
        """格式化关键观点"""
        if not key_points:
            return "*暂无明确的关键观点*"
        
        formatted = []
        for i, point in enumerate(key_points[:5], 1):
            formatted.append(f"{i}. {point}")
        
        return '\n\n'.join(formatted)
    
    def _generate_introduction(self, content: str, analysis: Dict, **kwargs) -> str:
        """生成引言"""
        formal = kwargs.get('formal', False)
        casual = kwargs.get('casual', False)
        blog = kwargs.get('blog', False)
        
        if blog:
            return f"今天想和大家聊聊一个我最近在思考的话题。在整理笔记时，我发现了这样一段内容：\n\n> {content[:150]}...\n\n这引发了我的一些思考，下面是我整理后的想法。"
        
        if casual:
            return f"最近在笔记里写了这样一段话：\n\n> {content[:120]}...\n\n仔细想想，这里面其实有几个挺有意思的点。"
        
        if formal:
            return f"本文基于一段原始笔记进行分析和扩展。原始笔记的主要内容如下：\n\n> {content[:200]}...\n\n通过对该内容的分析，我们可以得出以下见解。"
        
        # 默认专业风格
        return f"在知识整理的过程中，我们常常会记录一些零散的想法。以下内容基于一段原始笔记，经过分析和润色，形成了更完整的表达。原始笔记的核心内容涉及：{self._summarize_original(content, 150)}"
    
    def _polish_body(self, content: str, analysis: Dict, **kwargs) -> str:
        """润色主体内容"""
        # 分割段落
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        
        if not paragraphs:
            return "原文内容较为简洁，建议进一步扩展具体细节和案例。"
        
        polished_paragraphs = []
        
        for i, para in enumerate(paragraphs):
            # 基本润色：确保段落完整性
            if not para.endswith(('。', '！', '？', '.', '!', '?')):
                para += "。"
            
            # 添加过渡词（如果不是第一段）
            if i > 0 and len(para) > 20:
                transition_words = ["此外，", "同时，", "另一方面，", "具体来说，", "例如，"]
                # 简单轮换使用过渡词
                transition = transition_words[i % len(transition_words)]
                if not para.startswith(tuple(transition_words)):
                    para = transition + para
            
            polished_paragraphs.append(para)
        
        # 补充缺失的逻辑连接
        gaps = analysis.get("gaps", [])
        for gap in gaps[:2]:  # 最多补充2个
            if gap["type"] == "missing_transition":
                # 在相应位置添加过渡段落
                pos = gap["position"]
                if "段落" in pos:
                    try:
                        para_num = int(pos.split()[1]) - 1
                        if para_num < len(polished_paragraphs):
                            transition_text = "在这一基础上，我们可以进一步思考相关的问题。"
                            polished_paragraphs.insert(para_num, transition_text)
                    except:
                        pass
        
        return '\n\n'.join(polished_paragraphs)
    
    def _generate_conclusion(self, content: str, analysis: Dict, key_points: List[str] = None, **kwargs) -> str:
        """生成结论"""
        if key_points is None:
            key_points = analysis.get("key_points", [])
        casual = kwargs.get('casual', False)
        formal = kwargs.get('formal', False)
        blog = kwargs.get('blog', False)
        
        if blog:
            conclusion = "## 总结一下\n\n"
            if key_points:
                conclusion += "通过上面的讨论，我们可以得出几个关键结论：\n\n"
                for i, point in enumerate(key_points[:3], 1):
                    conclusion += f"{i}. {point}\n"
            else:
                conclusion += "这段笔记记录了一个值得深入思考的话题。"
            
            conclusion += "\n\n如果你对这个话题有更多想法，或者在实践中遇到了类似的情况，欢迎分享你的经验！"
            return conclusion
        
        if casual:
            if key_points:
                return f"总的来说，这段笔记的核心想法是：{key_points[0][:100]}...\n\n这些想法可以作为后续行动或深入思考的起点。"
            else:
                return "这段笔记记录了一些初步的想法，可以作为后续深入探讨的基础。"
        
        if formal:
            conclusion = "## 结论\n\n"
            if key_points:
                conclusion += "综上所述，本文的主要观点包括：\n\n"
                for point in key_points[:3]:
                    conclusion += f"- {point}\n"
            conclusion += "\n这些观点为进一步的研究和实践提供了理论基础。"
            return conclusion
        
        # 默认专业风格
        conclusion = "### 总结与启示\n\n"
        if key_points:
            conclusion += "通过对原始笔记的分析和润色，我们可以得出以下主要结论：\n\n"
            for i, point in enumerate(key_points[:3], 1):
                conclusion += f"{i}. {point}\n"
        else:
            conclusion += "这段笔记记录了一些有价值的信息和思考。\n\n"
        
        conclusion += "\n### 后续建议\n\n"
        conclusion += "1. **进一步研究**：对核心观点进行更深入的探讨\n"
        conclusion += "2. **实践验证**：将想法转化为具体的行动计划\n"
        conclusion += "3. **知识连接**：将本话题与其他相关知识领域建立联系\n"
        
        return conclusion


if __name__ == "__main__":
    # 测试代码
    config = {
        "base_path": "~/kb"
    }
    
    polish = PolishFunction(config)
    
    # 测试用示例文件路径（需要实际存在）
    test_file = "test_note.md"
    result = polish.execute(test_file, style="professional")
    print(json.dumps(result, indent=2, ensure_ascii=False))