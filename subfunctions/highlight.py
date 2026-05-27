#!/usr/bin/env python3
"""
Highlight Function - 点评功能

发现思维亮点、独特视角、进步痕迹
对应 AI 专属大脑八大功能 #2 "点评：发现你的闪光点"
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import re
import hashlib
from collections import defaultdict, Counter
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


class HighlightFunction:
    """点评功能实现"""
    
    def __init__(self, config: dict):
        self.config = config
        self.base_path = Path(config.get("base_path", "~/kb")).expanduser()
        self.resources_path = self.base_path / "03-Resources"
        self.output_path = self.base_path / "outputs" / "highlights"
        self.output_path.mkdir(parents=True, exist_ok=True)
        
        # 缓存已分析的文件哈希，避免重复分析
        self.analyzed_hashes = set()
        self.concept_history = defaultdict(list)  # 概念 -> [出现时间, 文件路径]
        self.original_concepts = Counter()  # 个人原创概念计数
        self.cross_domain_connections = []  # 跨领域连接记录
        
    def execute(self, 
                days: int = 7,
                note_path: Optional[str] = None,
                output_format: str = "markdown") -> Dict[str, Any]:
        """
        执行点评功能
        
        Args:
            days: 分析的时间范围（天数）
            note_path: 指定笔记目录路径（默认 03-Resources 下所有子目录）
            output_format: 输出格式（markdown|json）
        
        Returns:
            点评结果
        """
        # 确定分析目录
        if note_path:
            analysis_path = Path(note_path).expanduser()
        else:
            analysis_path = self.resources_path
        
        if not analysis_path.exists():
            return {
                "status": "error",
                "message": f"分析目录不存在：{analysis_path}",
                "timestamp": datetime.now().isoformat()
            }
        
        # 计算时间范围
        cutoff_date = datetime.now() - timedelta(days=days)
        
        # 扫描所有笔记文件
        all_notes = self._scan_notes(analysis_path, cutoff_date)
        
        if not all_notes:
            return {
                "status": "warning",
                "message": f"在 {days} 天内未找到笔记文件",
                "timestamp": datetime.now().isoformat()
            }
        
        # 分析笔记内容
        analysis_results = self._analyze_notes(all_notes)
        
        # 生成报告
        report = self._generate_report(analysis_results, days)
        
        # 保存报告
        report_file = self._save_report(report, output_format)
        
        # 生成点评笔记
        highlight_note = self._create_highlight_note(analysis_results, report_file)
        
        return {
            "status": "success",
            "days_analyzed": days,
            "notes_count": len(all_notes),
            "analysis_results": analysis_results,
            "report_path": str(report_file),
            "highlight_note_path": str(highlight_note) if highlight_note else None,
            "timestamp": datetime.now().isoformat()
        }
    
    def _scan_notes(self, base_path: Path, cutoff_date: datetime) -> List[Dict]:
        """扫描指定时间范围内的笔记文件"""
        notes = []
        MAX_NOTES = 200  # 硬限制，避免超时
        
        # 支持递归扫描，优先用 mtime 过滤避免读取所有文件
        for md_file in base_path.rglob("*.md"):
            if len(notes) >= MAX_NOTES:
                break
                
            # 跳过隐藏文件和系统文件
            if md_file.name.startswith('.') or md_file.name.startswith('_'):
                continue
                
            # 先用 mtime 过滤，避免读取不在范围内的文件
            try:
                mtime = datetime.fromtimestamp(md_file.stat().st_mtime)
            except OSError:
                continue
            
            if mtime < cutoff_date:
                continue
            
            # 文件太大跳过（超过 500KB）
            if md_file.stat().st_size > 512000:
                continue
            
            try:
                content = md_file.read_text(encoding='utf-8')
                file_hash = hashlib.md5(content.encode()).hexdigest()
                
                # 跳过已分析的文件（基于哈希）
                if file_hash in self.analyzed_hashes:
                    continue
                
                notes.append({
                    "path": str(md_file),
                    "filename": md_file.name,
                    "mtime": mtime.isoformat(),
                    "content": content,
                    "hash": file_hash,
                    "relative_path": str(md_file.relative_to(base_path))
                })
                
                self.analyzed_hashes.add(file_hash)
                
            except Exception as e:
                print(f"读取文件失败 {md_file}: {e}")
                continue
        
        return notes
    
    def _analyze_notes(self, notes: List[Dict]) -> Dict[str, Any]:
        """分析笔记内容，发现闪光点"""
        results = {
            "new_concepts": [],      # 新出现的概念/术语
            "first_mentions": [],    # 首次提出的观点
            "cross_domain": [],      # 跨领域连接
            "cognitive_upgrades": [], # 认知升级
            "original_concepts": [], # 高频原创概念
            "unique_perspectives": [], # 独特视角
            "progress_traces": []    # 进步痕迹
        }
        
        for note in notes:
            # 提取元数据
            metadata = self._extract_metadata(note["content"])
            
            # 分析内容
            content_analysis = self._analyze_content(note["content"], note["path"])
            
            file_path = note["path"]
            
            # 检测新概念
            new_concepts = self._detect_new_concepts(content_analysis.get("concepts", []), 
                                                    note["mtime"], file_path)
            if new_concepts:
                results["new_concepts"].extend(new_concepts)
            
            # 检测首次提及的观点
            first_mentions = self._detect_first_mentions(content_analysis.get("claims", []), 
                                                        note["mtime"], file_path)
            if first_mentions:
                results["first_mentions"].extend(first_mentions)
            
            # 检测跨领域连接
            cross_links = self._detect_cross_domain(content_analysis.get("domains", []), 
                                                   content_analysis.get("connections", []),
                                                   file_path)
            if cross_links:
                results["cross_domain"].extend(cross_links)
            
            # 检测认知升级
            upgrades = self._detect_cognitive_upgrade(note["content"], file_path)
            if upgrades:
                results["cognitive_upgrades"].extend(upgrades)
            
            # 检测原创概念
            original = self._detect_original_concepts(content_analysis.get("phrases", []), 
                                                     note["mtime"], file_path)
            if original:
                results["original_concepts"].extend(original)
            
            # 检测独特视角
            perspectives = self._detect_unique_perspective(content_analysis.get("insights", []), 
                                                          file_path)
            if perspectives:
                results["unique_perspectives"].extend(perspectives)
            
            # 检测进步痕迹
            progress = self._detect_progress_trace(note["content"], metadata, file_path)
            if progress:
                results["progress_traces"].extend(progress)
        
        # 统计高频原创概念
        if results["original_concepts"]:
            concept_counter = Counter([c["concept"] for c in results["original_concepts"]])
            results["top_original_concepts"] = concept_counter.most_common(10)
        
        return results
    
    def _extract_metadata(self, content: str) -> Dict:
        """从笔记中提取元数据（Front Matter）"""
        metadata = {}
        
        # 尝试解析 YAML Front Matter
        yaml_pattern = r'^---\s*\n(.*?)\n---\s*\n'
        match = re.search(yaml_pattern, content, re.DOTALL | re.MULTILINE)
        
        if match:
            if HAS_YAML:
                try:
                    metadata = yaml.safe_load(match.group(1)) or {}
                except yaml.YAMLError:
                    pass
            else:
                # 简单解析 key: value 格式
                yaml_content = match.group(1)
                for line in yaml_content.split('\n'):
                    if ':' in line:
                        key, value = line.split(':', 1)
                        metadata[key.strip()] = value.strip()
        
        return metadata
    
    def _analyze_content(self, content: str, file_path: str) -> Dict:
        """分析笔记内容，提取关键信息"""
        analysis = {
            "concepts": [],      # 提取的概念/术语
            "claims": [],        # 提出的观点/主张
            "domains": [],       # 涉及的领域
            "connections": [],   # 提到的连接/关系
            "insights": [],      # 洞察/见解
            "phrases": []        # 独特短语
        }
        
        # 清理内容（移除 Front Matter 和代码块）
        clean_content = self._clean_content(content)
        
        # 提取概念（大写字母开头的名词短语、带引号的术语）
        concept_patterns = [
            r'["\']([^"\']+?)["\']',  # 引号内的术语
            r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b',  # 大写开头的名词短语
            r'【([^】]+)】',  # 中文括号内的术语
            r'《([^》]+)》',  # 书名号内的术语
        ]
        
        for pattern in concept_patterns:
            matches = re.findall(pattern, clean_content)
            for m in matches:
                m = m.strip()
                if len(m) > 1 and not m.startswith('http'):
                    analysis["concepts"].append(m)
        
        # 过滤无效概念
        stop_concepts = {'The', 'And', 'For', 'Not', 'But', 'Are', 'Was', 'Has', 'Had',
                         'This', 'That', 'With', 'From', 'Have', 'Been', 'More', 'Some',
                         'All', 'New', 'Can', 'One', 'Two', 'Hi', 'Stars', 'Anti', 'Distill',
                         'CPU', 'GPU', 'API', 'HTTP', 'SSL', 'PDF', 'HTML', 'CSS', 'SQL',
                         'VIP', 'APP', 'OK', 'AI', 'ID'}
        analysis["concepts"] = [c for c in analysis["concepts"] 
                                if c not in stop_concepts and not c.startswith('http')]
        
        # 提取观点（包含"我认为"、"我觉得"、"我的观点是"等）
        claim_patterns = [
            r'(?:我认为|我觉得|我的观点是|在我看来|据我观察)[，。：:]([^。！？]+[。！？])',
            r'([^。！？]*?(?:应该|必须|需要|应当|建议)[^。！？]*[。！？])',
            r'([^。！？]*?(?:发现|意识到|认识到)[^。！？]*[。！？])',
        ]
        
        for pattern in claim_patterns:
            matches = re.findall(pattern, clean_content)
            analysis["claims"].extend([m.strip() for m in matches if len(m.strip()) > 5])
        
        # 提取领域关键词（基于已知领域列表）
        domains = ["AI", "人工智能", "机器学习", "深度学习", "投资", "基金", "理财", 
                  "产品", "运营", "编程", "技术", "心理学", "哲学", "经济", "金融",
                  "教育", "学习", "成长", "个人发展", "健康", "医学", "文学", "艺术"]
        
        found_domains = []
        for domain in domains:
            if domain in clean_content:
                found_domains.append(domain)
        analysis["domains"] = found_domains
        
        # 提取连接词（"就像"、"类似"、"如同"、"相当于"）
        connection_pattern = r'([^。！？]*?(?:就像|类似|如同|相当于|好比|如同)[^。！？]*[。！？])'
        connections = re.findall(connection_pattern, clean_content)
        analysis["connections"] = [c.strip() for c in connections if len(c.strip()) > 10]
        
        # 提取洞察（包含"启示"、"启发"、"领悟"等）
        insight_pattern = r'([^。！？]*?(?:启示是|启发是|领悟到|体会到|关键是)[^。！？]*[。！？])'
        insights = re.findall(insight_pattern, clean_content)
        analysis["insights"] = [i.strip() for i in insights if len(i.strip()) > 10]
        
        # 提取独特短语（4-8个字的短语）
        chinese_chars = re.findall(r'[\u4e00-\u9fff]{4,8}', clean_content)
        analysis["phrases"] = chinese_chars
        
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
        
        # 移除 Markdown 链接
        link_pattern = r'\[([^\]]+)\]\([^)]+\)'
        content = re.sub(link_pattern, r'\1', content)
        
        return content.strip()
    
    def _detect_new_concepts(self, concepts: List[str], timestamp: str, file_path: str) -> List[Dict]:
        """检测新出现的概念/术语"""
        new_concepts = []
        
        for concept in concepts:
            if concept not in self.concept_history:
                # 首次出现
                self.concept_history[concept].append({
                    "first_seen": timestamp,
                    "count": 1
                })
                new_concepts.append({
                    "concept": concept,
                    "first_seen": timestamp,
                    "source_file": file_path,
                    "type": "new_concept"
                })
            else:
                # 更新计数
                self.concept_history[concept][0]["count"] += 1
        
        return new_concepts
    
    def _detect_first_mentions(self, claims: List[str], timestamp: str, file_path: str) -> List[Dict]:
        """检测首次提出的观点"""
        first_mentions = []
        
        for claim in claims:
            # 简单去重：检查是否包含已记录的观点关键词
            is_new = True
            for recorded_claim in self.concept_history.get("_claims", []):
                if claim[:50] in recorded_claim or recorded_claim[:50] in claim:
                    is_new = False
                    break
            
            if is_new:
                # 记录新观点
                if "_claims" not in self.concept_history:
                    self.concept_history["_claims"] = []
                self.concept_history["_claims"].append(claim[:100])  # 只存前100字符
                
                first_mentions.append({
                    "claim": claim[:200],  # 截断
                    "first_seen": timestamp,
                    "source_file": file_path,
                    "type": "first_mention"
                })
        
        return first_mentions
    
    def _detect_cross_domain(self, domains: List[str], connections: List[str], file_path: str) -> List[Dict]:
        """检测跨领域连接"""
        cross_links = []
        
        if len(domains) >= 2:
            # 多个领域出现在同一笔记中
            cross_links.append({
                "domains": domains,
                "connections": connections,
                "source_file": file_path,
                "type": "multi_domain"
            })
        
        # 检查连接语句是否涉及跨领域
        for connection in connections:
            # 简单检测：连接语句中是否包含不同领域的词汇
            domain_keywords = {
                "技术": ["代码", "编程", "算法", "AI", "人工智能", "机器学习"],
                "金融": ["投资", "基金", "理财", "股票", "经济", "资产"],
                "个人成长": ["学习", "成长", "习惯", "效率", "目标", "反思"],
                "心理学": ["认知", "情绪", "行为", "动机", "潜意识", "心理"]
            }
            
            found_domains = []
            for domain, keywords in domain_keywords.items():
                if any(keyword in connection for keyword in keywords):
                    found_domains.append(domain)
            
            if len(found_domains) >= 2:
                cross_link = {
                    "connection": connection[:150],
                    "domains": found_domains,
                    "source_file": file_path,
                    "type": "cross_domain_connection"
                }
                cross_links.append(cross_link)
                self.cross_domain_connections.append(cross_link)
        
        return cross_links
    
    def _detect_cognitive_upgrade(self, content: str, file_path: str) -> List[Dict]:
        """检测认知升级（如"以前认为X，现在发现Y"）"""
        upgrades = []
        
        # 模式匹配：认知升级的常见表达
        upgrade_patterns = [
            r'以前(?:认为|以为|觉得)([^，。]+?)[，。](?:现在|如今|后来)(?:发现|意识到|认识到)([^。！？]+[。！？])',
            r'曾经(?:认为|以为)([^，。]+?)[，。]但(?:现在|如今)(?:明白|知道|理解)([^。！？]+[。！？])',
            r'从([^到]+?)到([^的]+?)的转变',
            r'认知(?:升级|进化|改变)[：:]([^。！？]+[。！？])',
        ]
        
        for pattern in upgrade_patterns:
            matches = re.findall(pattern, content)
            for match in matches:
                if len(match) == 2:
                    old_view, new_view = match
                    upgrades.append({
                        "old_view": old_view.strip(),
                        "new_view": new_view.strip(),
                        "source_file": file_path,
                        "type": "cognitive_upgrade"
                    })
                elif len(match) == 1:
                    upgrades.append({
                        "upgrade_description": match[0].strip(),
                        "source_file": file_path,
                        "type": "cognitive_upgrade"
                    })
        
        return upgrades
    
    def _detect_original_concepts(self, phrases: List[str], timestamp: str, file_path: str) -> List[Dict]:
        """检测个人原创概念"""
        original_concepts = []
        
        # 原创概念的启发式规则：
        # 1. 包含"我的"、"个人"、"自己"等
        # 2. 包含"方法论"、"框架"、"模型"等
        # 3. 独特的4-6字短语
        
        for phrase in phrases:
            # 检查是否包含原创性词汇
            originality_indicators = ["我的", "个人", "自己", "原创", "自创", "独创", 
                                     "方法论", "框架", "模型", "体系", "系统"]
            
            if any(indicator in phrase for indicator in originality_indicators):
                self.original_concepts[phrase] += 1
                original_concepts.append({
                    "concept": phrase,
                    "first_seen": timestamp,
                    "source_file": file_path,
                    "type": "original_concept"
                })
        
        return original_concepts
    
    def _detect_unique_perspective(self, insights: List[str], file_path: str) -> List[Dict]:
        """检测独特视角"""
        unique_perspectives = []
        
        for insight in insights:
            # 简单启发：包含"独特"、"不同"、"新颖"等词汇，或者有对比结构
            uniqueness_indicators = ["独特", "不同", "新颖", "创新", "另类", "特别", 
                                   "与众不同", "独到", "新鲜", "突破"]
            
            if any(indicator in insight for indicator in uniqueness_indicators):
                unique_perspectives.append({
                    "insight": insight[:200],
                    "source_file": file_path,
                    "type": "unique_perspective"
                })
        
        return unique_perspectives
    
    def _detect_progress_trace(self, content: str, metadata: Dict, file_path: str) -> List[Dict]:
        """检测进步痕迹"""
        progress_traces = []
        
        # 检查是否有学习/进步的词汇
        progress_indicators = ["进步", "提升", "提高", "改进", "优化", "完善", 
                              "成长", "发展", "突破", "超越", "升级", "进化",
                              "学会了", "掌握了", "理解了", "做到了", "完成了"]
        
        for indicator in progress_indicators:
            if indicator in content:
                # 提取相关句子
                sentences = re.split(r'[。！？]', content)
                for sentence in sentences:
                    if indicator in sentence:
                        progress_traces.append({
                            "progress_indicator": indicator,
                            "context": sentence.strip()[:150],
                            "source_file": file_path,
                            "type": "progress_trace"
                        })
                        break
        
        return progress_traces
    
    def _generate_report(self, analysis_results: Dict, days: int) -> str:
        """生成闪光点报告（Markdown格式）"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = f"""# 🔍 思维闪光点报告

**分析时间**：{timestamp}  
**分析范围**：最近 {days} 天  
**发现亮点**：{sum(len(v) for k, v in analysis_results.items() if k not in ['top_original_concepts'])} 个

---

## 📈 新概念涌现

{self._format_list(analysis_results.get('new_concepts', []), 'concept')}

---

## 💡 首次提出的观点

{self._format_list(analysis_results.get('first_mentions', []), 'claim')}

---

## 🔗 跨领域连接

{self._format_list(analysis_results.get('cross_domain', []), 'domains', is_list=True)}

---

## 🧠 认知升级

{self._format_list(analysis_results.get('cognitive_upgrades', []), 'new_view', alt_key='upgrade_description')}

---

## 🎨 原创概念

{self._format_list(analysis_results.get('original_concepts', []), 'concept')}

### 🏆 高频原创概念
{self._format_top_concepts(analysis_results.get('top_original_concepts', []))}

---

## 👁️ 独特视角

{self._format_list(analysis_results.get('unique_perspectives', []), 'insight')}

---

## 📊 进步痕迹

{self._format_list(analysis_results.get('progress_traces', []), 'context', alt_key='progress_indicator')}

---

## 📋 统计摘要

- **新概念**：{len(analysis_results.get('new_concepts', []))} 个
- **首次观点**：{len(analysis_results.get('first_mentions', []))} 个
- **跨领域连接**：{len(analysis_results.get('cross_domain', []))} 个
- **认知升级**：{len(analysis_results.get('cognitive_upgrades', []))} 次
- **原创概念**：{len(analysis_results.get('original_concepts', []))} 个
- **独特视角**：{len(analysis_results.get('unique_perspectives', []))} 个
- **进步痕迹**：{len(analysis_results.get('progress_traces', []))} 处

---

> 报告生成时间：{timestamp}  
> 生成工具：Highlight Function (AI专属大脑 #2 "点评：发现你的闪光点")
"""
        
        return report
    
    def _format_list(self, items: List[Dict], key: str, alt_key: str = None, is_list: bool = False) -> str:
        """格式化列表项"""
        if not items:
            return "*暂无发现*"
        
        formatted = []
        for i, item in enumerate(items[:20], 1):  # 最多显示20项
            source = item.get('source_file', '未知')
            filename = Path(source).name if source != '未知' else '未知文件'
            
            if is_list and key in item:
                value = ', '.join(item[key]) if isinstance(item[key], list) else str(item[key])
            else:
                value = item.get(key, '')
                if not value and alt_key:
                    value = item.get(alt_key, '')
            
            formatted.append(f"{i}. **{value}**  \n   📍 来源：`{filename}`")
        
        return '\n\n'.join(formatted)
    
    def _format_top_concepts(self, top_concepts: List[Tuple[str, int]]) -> str:
        """格式化高频概念"""
        if not top_concepts:
            return "*暂无高频原创概念*"
        
        formatted = []
        for concept, count in top_concepts:
            formatted.append(f"- **{concept}**（出现 {count} 次）")
        
        return '\n'.join(formatted)
    
    def _save_report(self, report: str, output_format: str) -> Path:
        """保存报告到文件"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if output_format == "json":
            # 暂时只实现 Markdown 格式
            output_format = "markdown"
        
        filename = f"highlight_report_{timestamp}.md"
        report_file = self.output_path / filename
        
        report_file.write_text(report, encoding='utf-8')
        
        return report_file
    
    def _create_highlight_note(self, analysis_results: Dict, report_file: Path) -> Optional[Path]:
        """生成点评笔记，打回 Obsidian 的 Articles 目录"""
        if not analysis_results:
            return None
        
        # 确定 Articles 目录
        articles_path = self.resources_path / "Articles"
        articles_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        note_filename = f"highlight_notes_{timestamp}.md"
        note_path = articles_path / note_filename
        
        # 提取最重要的闪光点（最多5个）
        top_highlights = []
        
        # 从各类闪光点中各取1-2个
        for category in ['new_concepts', 'first_mentions', 'cross_domain', 
                        'cognitive_upgrades', 'original_concepts']:
            items = analysis_results.get(category, [])
            if items:
                top_highlights.append(items[0])
                if len(items) > 1 and len(top_highlights) < 5:
                    top_highlights.append(items[1])
        
        # 生成笔记内容
        note_content = f"""---
title: "思维闪光点点评 - {datetime.now().strftime('%Y-%m-%d')}"
type: highlight_note
tags: [点评, 闪光点, 思维分析]
created: {datetime.now().isoformat()}
source_report: {report_file.name}
---

# 💎 今日思维闪光点

**发现时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}  
**分析报告**：[[{report_file.name}]]

---

## 🏆 最值得关注的闪光点

"""
        
        # 添加闪光点详情
        for i, highlight in enumerate(top_highlights[:5], 1):
            note_content += f"\n### {i}. {self._get_highlight_title(highlight)}\n\n"
            note_content += f"**内容**：{self._get_highlight_content(highlight)}\n\n"
            note_content += f"**来源**：`{Path(highlight.get('source_file', '')).name}`\n"
            note_content += f"**类型**：{highlight.get('type', '未知')}\n\n"
        
        note_content += f"""
---

## 📈 整体观察

本次分析发现了 **{sum(len(v) for k, v in analysis_results.items() if k not in ['top_original_concepts'])}** 个思维闪光点，涵盖：

- **新概念涌现**：{len(analysis_results.get('new_concepts', []))} 个
- **认知升级**：{len(analysis_results.get('cognitive_upgrades', []))} 次
- **跨领域连接**：{len(analysis_results.get('cross_domain', []))} 个
- **原创概念**：{len(analysis_results.get('original_concepts', []))} 个

---

## 🎯 后续行动建议

1. **深化原创概念**：将高频原创概念发展为完整的方法论
2. **连接闪光点**：将相关闪光点连接起来，形成知识网络
3. **定期回顾**：每周回顾闪光点，观察思维进化轨迹
4. **分享输出**：将独特视角整理成文章或分享

---

> 本笔记由 Highlight Function 自动生成  
> 对应 AI 专属大脑 #2 "点评：发现你的闪光点"
"""
        
        note_path.write_text(note_content, encoding='utf-8')
        return note_path
    
    def _get_highlight_title(self, highlight: Dict) -> str:
        """获取闪光点标题"""
        highlight_type = highlight.get('type', '')
        
        type_titles = {
            'new_concept': '🆕 新概念',
            'first_mention': '💡 首次观点',
            'cross_domain': '🔗 跨领域连接',
            'cognitive_upgrade': '🧠 认知升级',
            'original_concept': '🎨 原创概念',
            'unique_perspective': '👁️ 独特视角',
            'progress_trace': '📊 进步痕迹'
        }
        
        return type_titles.get(highlight_type, '🌟 闪光点')
    
    def _get_highlight_content(self, highlight: Dict) -> str:
        """获取闪光点内容摘要"""
        if 'concept' in highlight:
            return highlight['concept']
        elif 'claim' in highlight:
            return highlight['claim'][:100] + '...'
        elif 'new_view' in highlight:
            return f"从「{highlight.get('old_view', '')}」升级为「{highlight['new_view']}」"
        elif 'domains' in highlight:
            return f"连接 {', '.join(highlight['domains'])} 领域"
        elif 'insight' in highlight:
            return highlight['insight'][:100] + '...'
        elif 'context' in highlight:
            return highlight['context'][:100] + '...'
        else:
            return str(highlight)[:100] + '...'


if __name__ == "__main__":
    # 测试代码
    config = {
        "base_path": "~/kb"
    }
    
    highlight = HighlightFunction(config)
    result = highlight.execute(days=3)
    print(json.dumps(result, indent=2, ensure_ascii=False))