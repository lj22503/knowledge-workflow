#!/usr/bin/env python3
"""
Unify Function - 打通功能

打通 Obsidian Resources 下所有知识源（weread/shimo/GetNotes/WeChatArticles等）
对应 AI 专属大脑八大功能 #7 "打通知识资产"
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Set, Tuple
import re
from collections import defaultdict, Counter
import hashlib


class UnifyFunction:
    """打通功能实现"""
    
    def __init__(self, config: dict):
        self.config = config
        self.base_path = Path(config.get("base_path", "~/kb")).expanduser()
        self.resources_path = Path(config.get("resources_path", "~/Documents/ObsidianVault/03-Resources")).expanduser()
        self.output_path = self.base_path / "outputs" / "unified"
        self.output_path.mkdir(parents=True, exist_ok=True)
        
        # 知识源定义
        self.knowledge_sources = {
            "weread": {
                "path": self.resources_path / "weread",
                "description": "微信读书划线笔记",
                "format": "有完整 Front Matter 元数据",
                "content_type": "书摘、读书笔记"
            },
            "shimo": {
                "path": self.resources_path / "shimo",
                "description": "石墨文档工作笔记",
                "format": "无 Front Matter，业务文档格式",
                "content_type": "工作记录、业务分析"
            },
            "GetNotes": {
                "path": self.resources_path / "GetNotes",
                "description": "Get笔记App摘录",
                "format": "简单 Front Matter",
                "content_type": "碎片想法、灵感记录"
            },
            "WeChatArticles": {
                "path": self.resources_path / "WeChatArticles",
                "description": "微信公众号文章",
                "format": "有 MOC 地图和双链",
                "content_type": "公众号文章、深度分析"
            }
        }
    
    def execute(self, 
                resources_path: Optional[str] = None,
                min_keyword_freq: int = 2,
                max_cross_connections: int = 20) -> Dict[str, Any]:
        """
        执行打通功能
        
        Args:
            resources_path: 03-Resources 目录路径（可选）
            min_keyword_freq: 最小关键词频率
            max_cross_connections: 最大跨源连接建议数
        
        Returns:
            打通结果
        """
        # 设置资源路径
        if resources_path:
            self.resources_path = Path(resources_path).expanduser()
        
        if not self.resources_path.exists():
            return {
                "status": "error",
                "message": f"资源目录不存在：{self.resources_path}",
                "timestamp": datetime.now().isoformat()
            }
        
        print(f"开始扫描资源目录：{self.resources_path}")
        
        # 扫描所有知识源
        all_sources_data = {}
        total_notes = 0
        
        for source_name, source_info in self.knowledge_sources.items():
            source_path = source_info["path"]
            if not source_path.exists():
                print(f"警告：知识源 '{source_name}' 路径不存在：{source_path}")
                continue
            
            print(f"扫描 {source_name}...")
            source_data = self._scan_source(source_name, source_path)
            all_sources_data[source_name] = source_data
            total_notes += source_data["stats"]["total_notes"]
        
        if total_notes == 0:
            return {
                "status": "warning",
                "message": "未找到任何笔记文件",
                "timestamp": datetime.now().isoformat()
            }
        
        print(f"扫描完成，共处理 {total_notes} 个笔记文件")
        
        # 建立全局索引
        global_index = self._build_global_index(all_sources_data)
        
        # 生成跨源连接建议
        cross_connections = self._find_cross_connections(
            all_sources_data, global_index, max_cross_connections
        )
        
        # 生成格式标准化建议
        format_suggestions = self._find_format_suggestions(all_sources_data)
        
        # 发现跨源共同主题
        cross_themes = self._find_cross_themes(global_index, min_keyword_freq)
        
        # 生成统一索引 JSON
        unified_index = self._generate_unified_index(
            all_sources_data, global_index, cross_connections, cross_themes
        )
        
        # 保存统一索引
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        index_filename = f"knowledge_unified_index_{timestamp}.json"
        index_path = self.output_path / index_filename
        
        try:
            with open(index_path, 'w', encoding='utf-8') as f:
                json.dump(unified_index, f, ensure_ascii=False, indent=2)
        except Exception as e:
            return {
                "status": "error",
                "message": f"保存统一索引失败：{e}",
                "timestamp": datetime.now().isoformat()
            }
        
        # 生成打通报告
        unification_report = self._generate_unification_report(
            all_sources_data, global_index, cross_connections, 
            format_suggestions, cross_themes
        )
        
        report_filename = f"知识打通报告_{timestamp}.md"
        report_path = self.output_path / report_filename
        
        try:
            report_path.write_text(unification_report, encoding='utf-8')
        except Exception as e:
            return {
                "status": "error",
                "message": f"保存打通报告失败：{e}",
                "timestamp": datetime.now().isoformat()
            }
        
        return {
            "status": "success",
            "resources_path": str(self.resources_path),
            "sources_scanned": list(all_sources_data.keys()),
            "total_notes": total_notes,
            "global_keywords": len(global_index.get("keyword_to_notes", {})),
            "cross_connections_found": len(cross_connections),
            "format_suggestions": len(format_suggestions),
            "cross_themes_found": len(cross_themes),
            "unified_index_path": str(index_path),
            "unification_report_path": str(report_path),
            "timestamp": datetime.now().isoformat()
        }
    
    def _scan_source(self, source_name: str, source_path: Path) -> Dict[str, Any]:
        """扫描单个知识源"""
        source_data = {
            "name": source_name,
            "path": str(source_path),
            "notes": [],
            "stats": {
                "total_notes": 0,
                "total_size": 0,
                "notes_with_front_matter": 0,
                "notes_with_links": 0,
                "notes_with_tags": 0,
                "avg_note_size": 0,
                "keywords": defaultdict(int),
                "unique_keywords": set()
            }
        }
        
        notes = []
        total_size = 0
        
        for md_file in source_path.rglob("*.md"):
            try:
                content = md_file.read_text(encoding='utf-8', errors='ignore')
                stat = md_file.stat()
                
                note = {
                    "path": str(md_file),
                    "relative_path": str(md_file.relative_to(source_path)),
                    "name": md_file.name,
                    "stem": md_file.stem,
                    "size": stat.st_size,
                    "modified_time": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "source": source_name,
                    "content": content,
                    "lines": content.count('\n') + 1
                }
                
                # 提取 Front Matter
                front_matter = self._extract_front_matter(content)
                note.update(front_matter)
                
                # 提取链接和标签
                links_tags = self._extract_links_and_tags(content)
                note.update(links_tags)
                
                # 提取关键词
                keywords = self._extract_keywords(content)
                note.update(keywords)
                
                # 提取主题（基于文件名和内容）
                themes = self._extract_themes(note)
                note["themes"] = themes
                
                notes.append(note)
                total_size += stat.st_size
                
                # 更新统计
                if front_matter.get("has_front_matter"):
                    source_data["stats"]["notes_with_front_matter"] += 1
                if links_tags.get("link_count", 0) > 0:
                    source_data["stats"]["notes_with_links"] += 1
                if links_tags.get("tag_count", 0) > 0:
                    source_data["stats"]["notes_with_tags"] += 0
                
                # 收集关键词
                for keyword in keywords.get("keywords", []):
                    source_data["stats"]["keywords"][keyword] += 1
                    source_data["stats"]["unique_keywords"].add(keyword)
                
            except Exception as e:
                print(f"读取文件失败 {md_file}: {e}")
                continue
        
        source_data["notes"] = notes
        source_data["stats"]["total_notes"] = len(notes)
        source_data["stats"]["total_size"] = total_size
        if notes:
            source_data["stats"]["avg_note_size"] = total_size / len(notes)
        
        return source_data
    
    def _extract_front_matter(self, content: str) -> Dict:
        """提取 YAML Front Matter"""
        front_matter = {}
        
        yaml_pattern = r'^---\s*\n(.*?)\n---\s*\n'
        match = re.search(yaml_pattern, content, re.DOTALL | re.MULTILINE)
        
        if match:
            yaml_content = match.group(1)
            for line in yaml_content.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    front_matter[key.strip()] = value.strip()
        
        return {
            "has_front_matter": bool(front_matter),
            "front_matter": front_matter,
            "title": front_matter.get("title", ""),
            "tags": front_matter.get("tags", ""),
            "date": front_matter.get("date", ""),
            "status": front_matter.get("status", ""),
            "author": front_matter.get("author", ""),
            "source_url": front_matter.get("url", front_matter.get("source", ""))
        }
    
    def _extract_links_and_tags(self, content: str) -> Dict:
        """提取链接和标签"""
        # 提取双链 [[link]]
        wikilinks = re.findall(r'\[\[([^\]]+)\]\]', content)
        
        # 提取标签 #tag
        tags = re.findall(r'#([a-zA-Z0-9_\u4e00-\u9fa5\-]+)', content)
        
        # 提取外部链接
        markdown_links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)
        
        return {
            "wikilinks": wikilinks,
            "tags": tags,
            "markdown_links": markdown_links,
            "link_count": len(wikilinks) + len(markdown_links),
            "tag_count": len(tags)
        }
    
    def _extract_keywords(self, content: str) -> Dict:
        """提取关键词"""
        # 清理内容
        clean_content = self._clean_content(content)
        
        # 中文分词（简单按标点分割）
        sentences = re.split(r'[。！？；;，,、]', clean_content)
        words = []
        
        for sentence in sentences:
            # 提取中文词汇（2个字符以上）
            chinese_chars = re.findall(r'[\u4e00-\u9fa5]{2,}', sentence)
            words.extend(chinese_chars)
            
            # 提取英文单词（长度>3）
            english_words = re.findall(r'\b[a-zA-Z]{4,}\b', sentence)
            words.extend(english_words)
        
        # 统计词频
        word_freq = Counter(words)
        
        # 获取高频词（排除常见词）
        common_words = {"这个", "那个", "可以", "应该", "需要", "我们", "他们", "你们", "自己", "什么", "怎么", "为什么"}
        keywords = [(word, freq) for word, freq in word_freq.items() 
                   if word not in common_words and freq >= 2]
        keywords.sort(key=lambda x: x[1], reverse=True)
        
        return {
            "keywords": [word for word, _ in keywords[:20]],
            "keyword_freq": dict(keywords[:10]),
            "unique_words": len(set(words))
        }
    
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
        
        # 移除双链标记
        wikilink_pattern = r'\[\[([^\]]+)\]\]'
        content = re.sub(wikilink_pattern, r'\1', content)
        
        # 移除标签标记
        tag_pattern = r'#([a-zA-Z0-9_\u4e00-\u9fa5\-]+)'
        content = re.sub(tag_pattern, r'\1', content)
        
        return content.strip()
    
    def _extract_themes(self, note: Dict) -> List[str]:
        """提取主题"""
        themes = []
        
        # 从路径推断
        path = note.get("relative_path", "")
        if "/" in path:
            dirs = path.split("/")
            if len(dirs) > 1:
                themes.append(dirs[0])  # 第一级目录
        
        # 从文件名推断
        name = note.get("name", "")
        if "调研" in name:
            themes.append("调研")
        if "分析" in name:
            themes.append("分析")
        if "报告" in name:
            themes.append("报告")
        if "总结" in name:
            themes.append("总结")
        
        # 从内容关键词推断
        keywords = note.get("keywords", [])
        for keyword in keywords[:5]:
            if len(keyword) >= 2:
                themes.append(keyword)
        
        # 从 Front Matter 标签推断
        tags = note.get("tags", "")
        if tags:
            if isinstance(tags, str):
                # 解析标签字符串
                tag_list = re.findall(r'[\w\u4e00-\u9fa5\-]+', tags)
                themes.extend(tag_list[:3])
        
        return list(set(themes))[:5]  # 去重，最多5个
    
    def _build_global_index(self, all_sources_data: Dict[str, Dict]) -> Dict[str, Any]:
        """建立全局索引"""
        global_index = {
            "keyword_to_notes": defaultdict(list),  # 关键词 -> 笔记列表
            "note_to_keywords": defaultdict(list),   # 笔记 -> 关键词列表
            "source_stats": {},                      # 各知识源统计
            "theme_distribution": defaultdict(int),  # 主题分布
            "cross_source_keywords": defaultdict(set)  # 跨源关键词
        }
        
        # 收集所有笔记
        all_notes = []
        for source_name, source_data in all_sources_data.items():
            notes = source_data.get("notes", [])
            all_notes.extend(notes)
            
            # 记录源统计
            global_index["source_stats"][source_name] = source_data["stats"]
        
        # 建立关键词索引
        for note in all_notes:
            note_id = f"{note['source']}:{note['path']}"
            keywords = note.get("keywords", [])
            
            # 笔记 -> 关键词
            global_index["note_to_keywords"][note_id] = keywords
            
            # 关键词 -> 笔记
            for keyword in keywords:
                global_index["keyword_to_notes"][keyword].append({
                    "note_id": note_id,
                    "source": note["source"],
                    "path": note["path"],
                    "title": note.get("title", note["stem"]),
                    "keywords": keywords
                })
            
            # 主题分布
            themes = note.get("themes", [])
            for theme in themes:
                global_index["theme_distribution"][theme] += 1
            
            # 跨源关键词（出现在多个知识源的关键词）
            for keyword in keywords:
                global_index["cross_source_keywords"][keyword].add(note["source"])
        
        return global_index
    
    def _find_cross_connections(self, 
                               all_sources_data: Dict[str, Dict], 
                               global_index: Dict[str, Any],
                               max_connections: int) -> List[Dict]:
        """查找跨源连接建议"""
        connections = []
        
        # 获取所有笔记
        all_notes = []
        for source_name, source_data in all_sources_data.items():
            notes = source_data.get("notes", [])
            for note in notes:
                note["full_id"] = f"{note['source']}:{note['path']}"
                all_notes.append(note)
        
        # 查找跨源共同关键词
        cross_keywords = {}
        for keyword, sources in global_index["cross_source_keywords"].items():
            if len(sources) >= 2:  # 出现在至少2个知识源
                cross_keywords[keyword] = sources
        
        # 对每个跨源关键词，查找相关笔记
        for keyword, sources in list(cross_keywords.items())[:50]:  # 最多处理50个关键词
            source_notes = {}
            
            # 按知识源分组笔记
            for source_name in sources:
                source_notes[source_name] = []
            
            # 查找包含该关键词的笔记
            keyword_notes = global_index["keyword_to_notes"].get(keyword, [])
            for note_info in keyword_notes:
                source_name = note_info["source"]
                if source_name in source_notes:
                    source_notes[source_name].append(note_info)
            
            # 生成跨源连接建议
            source_names = list(sources)
            if len(source_names) >= 2:
                # 为每对知识源生成连接建议
                for i in range(len(source_names)):
                    for j in range(i+1, len(source_names)):
                        source_a = source_names[i]
                        source_b = source_names[j]
                        
                        notes_a = source_notes.get(source_a, [])
                        notes_b = source_notes.get(source_b, [])
                        
                        if notes_a and notes_b:
                            # 选择每个知识源中最相关的笔记
                            best_note_a = notes_a[0]
                            best_note_b = notes_b[0]
                            
                            connections.append({
                                "keyword": keyword,
                                "source_a": source_a,
                                "note_a": best_note_a,
                                "source_b": source_b,
                                "note_b": best_note_b,
                                "reason": f"共同关键词 '{keyword}' 连接 {source_a} 和 {source_b}",
                                "strength": len(notes_a) + len(notes_b)  # 连接强度
                            })
        
        # 按连接强度排序
        connections.sort(key=lambda x: x["strength"], reverse=True)
        
        return connections[:max_connections]
    
    def _find_format_suggestions(self, all_sources_data: Dict[str, Dict]) -> List[Dict]:
        """查找格式标准化建议"""
        suggestions = []
        
        for source_name, source_data in all_sources_data.items():
            notes = source_data.get("notes", [])
            
            # 针对不同知识源的特定建议
            if source_name == "shimo":
                # shimo 笔记通常没有 Front Matter
                for note in notes:
                    if not note.get("has_front_matter"):
                        suggestions.append({
                            "note_path": note["path"],
                            "source": source_name,
                            "issue": "缺少 Front Matter",
                            "suggestion": "添加 YAML Front Matter 包含 title、date、tags 等元数据",
                            "example_front_matter": {
                                "title": note.get("title", note["stem"]),
                                "date": datetime.now().strftime("%Y-%m-%d"),
                                "tags": ["shimo", "工作笔记"] + note.get("themes", [])[:3],
                                "source": "石墨文档",
                                "status": "processed"
                            }
                        })
            
            elif source_name == "GetNotes":
                # GetNotes 可能有简单 Front Matter，但可以优化
                for note in notes:
                    front_matter = note.get("front_matter", {})
                    if not front_matter.get("tags"):
                        suggestions.append({
                            "note_path": note["path"],
                            "source": source_name,
                            "issue": "缺少标签",
                            "suggestion": "添加 tags 字段以便分类和搜索",
                            "recommended_tags": note.get("keywords", [])[:5]
                        })
            
            elif source_name == "weread":
                # weread 通常有完整 Front Matter，但可以检查一致性
                for note in notes:
                    front_matter = note.get("front_matter", {})
                    if not front_matter.get("author"):
                        suggestions.append({
                            "note_path": note["path"],
                            "source": source_name,
                            "issue": "缺少作者信息",
                            "suggestion": "添加 author 字段记录书籍作者",
                            "note": "微信读书笔记通常应包含书籍作者信息"
                        })
        
        return suggestions[:20]  # 最多返回20个建议
    
    def _find_cross_themes(self, global_index: Dict[str, Any], min_freq: int) -> List[Dict]:
        """发现跨源共同主题"""
        cross_themes = []
        
        # 分析主题分布
        theme_distribution = global_index.get("theme_distribution", {})
        
        # 查找高频主题
        frequent_themes = [(theme, count) for theme, count in theme_distribution.items() 
                          if count >= min_freq]
        frequent_themes.sort(key=lambda x: x[1], reverse=True)
        
        # 分析每个高频主题
        for theme, count in frequent_themes[:20]:  # 最多分析20个主题
            # 查找包含该主题的笔记
            theme_notes = []
            for note_id, note_info in global_index.get("note_to_keywords", {}).items():
                # 简单检查：主题是否在笔记的关键词中
                if theme in note_info:
                    theme_notes.append(note_id)
            
            if theme_notes:
                # 分析知识源分布
                source_dist = defaultdict(int)
                for note_id in theme_notes:
                    source = note_id.split(":")[0]
                    source_dist[source] += 1
                
                cross_themes.append({
                    "theme": theme,
                    "total_notes": count,
                    "source_distribution": dict(source_dist),
                    "cross_source_count": len(source_dist),
                    "strength": count * len(source_dist)  # 主题强度
                })
        
        # 按主题强度排序
        cross_themes.sort(key=lambda x: x["strength"], reverse=True)
        
        return cross_themes[:10]  # 最多返回10个主题
    
    def _generate_unified_index(self, 
                               all_sources_data: Dict[str, Dict],
                               global_index: Dict[str, Any],
                               cross_connections: List[Dict],
                               cross_themes: List[Dict]) -> Dict[str, Any]:
        """生成统一索引 JSON"""
        timestamp = datetime.now().isoformat()
        
        unified_index = {
            "metadata": {
                "generated_at": timestamp,
                "resources_path": str(self.resources_path),
                "sources": list(all_sources_data.keys()),
                "total_notes": sum(s["stats"]["total_notes"] for s in all_sources_data.values())
            },
            "sources_summary": {},
            "global_statistics": {
                "total_keywords": len(global_index.get("keyword_to_notes", {})),
                "total_themes": len(global_index.get("theme_distribution", {})),
                "cross_source_keywords": len([k for k, v in global_index.get("cross_source_keywords", {}).items() 
                                            if len(v) >= 2]),
                "avg_keywords_per_note": 0
            },
            "cross_connections": [],
            "cross_themes": [],
            "format_suggestions": []
        }
        
        # 各知识源摘要
        for source_name, source_data in all_sources_data.items():
            stats = source_data["stats"]
            unified_index["sources_summary"][source_name] = {
                "notes_count": stats["total_notes"],
                "total_size": stats["total_size"],
                "avg_note_size": stats.get("avg_note_size", 0),
                "notes_with_front_matter": stats["notes_with_front_matter"],
                "notes_with_links": stats["notes_with_links"],
                "unique_keywords": len(stats["unique_keywords"]),
                "top_keywords": dict(Counter(stats["keywords"]).most_common(10))
            }
        
        # 跨源连接（简化版）
        for conn in cross_connections[:10]:
            unified_index["cross_connections"].append({
                "keyword": conn["keyword"],
                "connection": f"{conn['source_a']} ↔ {conn['source_b']}",
                "note_a_title": conn["note_a"]["title"],
                "note_b_title": conn["note_b"]["title"],
                "strength": conn["strength"]
            })
        
        # 跨源主题
        for theme in cross_themes:
            unified_index["cross_themes"].append({
                "theme": theme["theme"],
                "total_notes": theme["total_notes"],
                "sources_involved": list(theme["source_distribution"].keys()),
                "source_distribution": theme["source_distribution"]
            })
        
        # 计算平均关键词数
        total_notes = unified_index["metadata"]["total_notes"]
        total_keyword_occurrences = sum(len(keywords) for keywords in global_index["note_to_keywords"].values())
        if total_notes > 0:
            unified_index["global_statistics"]["avg_keywords_per_note"] = total_keyword_occurrences / total_notes
        
        return unified_index
    
    def _generate_unification_report(self,
                                    all_sources_data: Dict[str, Dict],
                                    global_index: Dict[str, Any],
                                    cross_connections: List[Dict],
                                    format_suggestions: List[Dict],
                                    cross_themes: List[Dict]) -> str:
        """生成打通报告"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        # 统计信息
        total_notes = sum(s["stats"]["total_notes"] for s in all_sources_data.values())
        total_keywords = len(global_index.get("keyword_to_notes", {}))
        cross_keywords = len([k for k, v in global_index.get("cross_source_keywords", {}).items() 
                             if len(v) >= 2])
        
        report = f"""# 🌉 知识资产打通报告

**生成时间**：{timestamp}  
**资源目录**：{self.resources_path}  
**总笔记数**：{total_notes}  
**总关键词数**：{total_keywords}  
**跨源关键词**：{cross_keywords}

---

## 📊 知识源概览

"""
        
        # 各知识源统计
        for source_name, source_data in all_sources_data.items():
            stats = source_data["stats"]
            source_info = self.knowledge_sources.get(source_name, {})
            
            report += f"\n### {source_name} - {source_info.get('description', '')}\n\n"
            report += f"- **笔记数量**：{stats['total_notes']}\n"
            report += f"- **总大小**：{stats['total_size']:,} 字节\n"
            report += f"- **平均笔记大小**：{stats.get('avg_note_size', 0):.0f} 字节\n"
            report += f"- **有 Front Matter**：{stats['notes_with_front_matter']} ({stats['notes_with_front_matter']/max(stats['total_notes'], 1)*100:.1f}%)\n"
            report += f"- **有链接**：{stats['notes_with_links']} ({stats['notes_with_links']/max(stats['total_notes'], 1)*100:.1f}%)\n"
            report += f"- **唯一关键词**：{len(stats['unique_keywords'])}\n"
            
            # 显示 top 5 关键词
            top_keywords = Counter(stats["keywords"]).most_common(5)
            if top_keywords:
                report += "- **高频关键词**："
                report += ", ".join([f"{k} ({v})" for k, v in top_keywords])
                report += "\n"
            
            report += f"- **格式特征**：{source_info.get('format', '未知')}\n"
            report += f"- **内容类型**：{source_info.get('content_type', '未知')}\n"
        
        report += f"""

---

## 🔗 跨源连接建议（{len(cross_connections)} 个）

这些连接可以帮助你打通不同知识源之间的知识：

"""
        
        if cross_connections:
            for i, conn in enumerate(cross_connections[:15], 1):  # 最多显示15个
                report += f"\n### {i}. {conn['keyword']}\n\n"
                report += f"**连接**：{conn['source_a']} ↔ {conn['source_b']}\n\n"
                report += f"**{conn['source_a']} 笔记**：[[{conn['note_a']['title']}]]\n"
                report += f"路径：{conn['note_a']['path']}\n\n"
                report += f"**{conn['source_b']} 笔记**：[[{conn['note_b']['title']}]]\n"
                report += f"路径：{conn['note_b']['path']}\n\n"
                report += f"**理由**：{conn['reason']}\n"
                report += f"**连接强度**：{conn['strength']}\n\n"
                report += "**建议行动**：\n"
                report += f"1. 在 {conn['source_a']} 笔记中添加 `[[{conn['note_b']['title']}]]`\n"
                report += f"2. 在 {conn['source_b']} 笔记中添加 `[[{conn['note_a']['title']}]]`\n"
                report += f"3. 创建关于 '{conn['keyword']}' 的 MOC 索引文件\n"
        else:
            report += "未发现跨源连接建议。\n"
        
        report += f"""

---

## 🎨 格式标准化建议（{len(format_suggestions)} 个）

这些建议可以帮助统一不同知识源的格式：

"""
        
        if format_suggestions:
            # 按知识源分组
            suggestions_by_source = defaultdict(list)
            for suggestion in format_suggestions:
                suggestions_by_source[suggestion["source"]].append(suggestion)
            
            for source_name, source_suggestions in suggestions_by_source.items():
                report += f"\n### {source_name}\n\n"
                for i, suggestion in enumerate(source_suggestions[:5], 1):  # 每个源最多5个
                    report += f"{i}. **{suggestion['issue']}**\n"
                    report += f"   笔记：{suggestion['note_path']}\n"
                    report += f"   建议：{suggestion['suggestion']}\n"
                    if "example_front_matter" in suggestion:
                        report += f"   示例 Front Matter：\n"
                        report += f"   ```yaml\n"
                        for key, value in suggestion["example_front_matter"].items():
                            report += f"   {key}: {value}\n"
                        report += f"   ```\n"
                    elif "recommended_tags" in suggestion:
                        report += f"   推荐标签：{', '.join(suggestion['recommended_tags'])}\n"
                    report += "\n"
        else:
            report += "未发现格式标准化建议。\n"
        
        report += f"""

---

## 🌐 跨源共同主题（{len(cross_themes)} 个）

这些主题跨越多个知识源，是你知识体系的核心：

"""
        
        if cross_themes:
            for i, theme in enumerate(cross_themes, 1):
                report += f"\n### {i}. {theme['theme']}\n\n"
                report += f"- **涉及笔记数**：{theme['total_notes']}\n"
                report += f"- **涉及知识源**：{len(theme['source_distribution'])} 个\n"
                report += f"- **主题强度**：{theme['strength']}\n\n"
                report += "**知识源分布**：\n"
                for source, count in theme["source_distribution"].items():
                    report += f"  - {source}: {count} 篇笔记\n"
                report += "\n**建议行动**：\n"
                report += f"1. 创建主题 MOC：`{theme['theme']} MOC.md`\n"
                report += f"2. 链接所有相关笔记\n"
                report += f"3. 撰写主题综述文章\n"
        else:
            report += "未发现跨源共同主题。\n"
        
        report += f"""

---

## 🚀 打通行动计划

### 第一阶段：建立连接（本周）

1. **选择3-5个跨源连接**，在笔记中添加双向链接
2. **创建1-2个主题 MOC**，整合跨知识源内容
3. **标准化5-10篇笔记格式**，添加缺失的 Front Matter

### 第二阶段：深化整合（本月）

1. **为每个跨源主题撰写综述文章**
2. **建立全局关键词索引页面**
3. **制定知识源同步规范**

### 第三阶段：持续维护（长期）

1. **每月运行一次打通分析**
2. **持续发现新的跨源连接**
3. **优化知识网络结构**

---

## 📈 关键发现

1. **知识孤岛**：{len([s for s in all_sources_data.values() if s['stats']['notes_with_links']/max(s['stats']['total_notes'], 1) < 0.3])} 个知识源的链接率低于30%
2. **格式差异**：{sum(1 for s in all_sources_data.values() if s['stats']['notes_with_front_matter']/max(s['stats']['total_notes'], 1) < 0.5)} 个知识源的 Front Matter 覆盖率低于50%
3. **核心主题**：发现 {len(cross_themes)} 个跨知识源共同主题
4. **连接机会**：发现 {len(cross_connections)} 个跨源连接机会

---

> 生成工具：Unify Function (AI专属大脑 #7 "打通知识资产")  
> 分析时间：{timestamp}
"""
        
        return report


if __name__ == "__main__":
    # 测试代码
    config = {
        "base_path": "~/kb",
        "resources_path": "~/Documents/ObsidianVault/03-Resources"
    }
    
    unify = UnifyFunction(config)
    
    # 测试打通
    result = unify.execute(min_keyword_freq=2, max_cross_connections=20)
    print(json.dumps(result, indent=2, ensure_ascii=False))