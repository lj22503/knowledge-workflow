#!/usr/bin/env python3
"""
Proactive Function - 主动功能

定期扫描知识库，发现"该做但还没做"的事
对应 AI 专属大脑八大功能 #5 "主动：主动来帮你"
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Set, Tuple
import re
from collections import defaultdict, Counter
import hashlib


class ProactiveFunction:
    """主动功能实现"""
    
    def __init__(self, config: dict):
        self.config = config
        self.base_path = Path(config.get("base_path", "~/kb")).expanduser()
        self.vault_path = Path(config.get("vault_path", "~/Documents/ObsidianVault")).expanduser()
        self.output_path = self.base_path / "outputs" / "proactive"
        self.output_path.mkdir(parents=True, exist_ok=True)
        
        # 默认扫描目录
        self.resources_path = self.vault_path / "03-Resources"
        self.articles_path = self.vault_path / "03-Resources" / "Articles"
        self.articles_path.mkdir(parents=True, exist_ok=True)
    
    def execute(self, 
                vault_path: Optional[str] = None,
                scan_depth: int = 3,
                min_notes_for_group: int = 3,
                max_age_days: int = 180) -> Dict[str, Any]:
        """
        执行主动扫描功能
        
        Args:
            vault_path: Obsidian 知识库路径（可选）
            scan_depth: 扫描深度（目录层级）
            min_notes_for_group: 可成稿笔记群的最小笔记数
            max_age_days: 该回顾的旧笔记的最大天数
        
        Returns:
            主动建议清单结果
        """
        # 设置知识库路径
        if vault_path:
            self.vault_path = Path(vault_path).expanduser()
        if not self.vault_path.exists():
            return {
                "status": "error",
                "message": f"知识库路径不存在：{self.vault_path}",
                "timestamp": datetime.now().isoformat()
            }
        
        # 扫描所有笔记
        print(f"开始扫描知识库：{self.vault_path}")
        all_notes = self._scan_all_notes(self.vault_path, max_depth=scan_depth)
        
        if not all_notes:
            return {
                "status": "warning",
                "message": "未找到任何笔记文件",
                "timestamp": datetime.now().isoformat()
            }
        
        print(f"扫描完成，共找到 {len(all_notes)} 个笔记文件")
        
        # 分析笔记
        analysis = self._analyze_notes(all_notes)
        
        # 检测"该做但还没做"的事
        suggestions = self._detect_suggestions(
            all_notes, analysis, min_notes_for_group, max_age_days
        )
        
        # 生成主动建议清单
        suggestion_report = self._generate_suggestion_report(suggestions, analysis)
        
        # 保存到 Articles 目录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"主动建议清单_{timestamp}.md"
        report_path = self.articles_path / report_filename
        
        try:
            report_path.write_text(suggestion_report, encoding='utf-8')
        except Exception as e:
            return {
                "status": "error",
                "message": f"保存建议清单失败：{e}",
                "timestamp": datetime.now().isoformat()
            }
        
        # 同时保存到 outputs 目录
        output_report_path = self.output_path / report_filename
        output_report_path.write_text(suggestion_report, encoding='utf-8')
        
        return {
            "status": "success",
            "vault_path": str(self.vault_path),
            "notes_scanned": len(all_notes),
            "suggestions_found": sum(len(s) for s in suggestions.values()),
            "suggestions_by_category": {k: len(v) for k, v in suggestions.items()},
            "report_path": str(report_path),
            "output_path": str(output_report_path),
            "timestamp": datetime.now().isoformat()
        }
    
    def _scan_all_notes(self, base_path: Path, max_depth: int = 3) -> List[Dict]:
        """扫描所有笔记文件"""
        notes = []
        
        for md_file in base_path.rglob("*.md"):
            # 计算深度
            depth = len(md_file.relative_to(base_path).parts)
            if depth > max_depth:
                continue
            
            try:
                content = md_file.read_text(encoding='utf-8', errors='ignore')
                stat = md_file.stat()
                
                note = {
                    "path": str(md_file),
                    "relative_path": str(md_file.relative_to(base_path)),
                    "name": md_file.name,
                    "stem": md_file.stem,
                    "size": stat.st_size,
                    "modified_time": datetime.fromtimestamp(stat.st_mtime),
                    "created_time": datetime.fromtimestamp(stat.st_ctime),
                    "content": content,
                    "lines": content.count('\n') + 1,
                    "depth": depth,
                    "parent_dir": md_file.parent.name,
                    "full_parent": str(md_file.parent)
                }
                
                # 提取 Front Matter
                note.update(self._extract_front_matter(content))
                
                # 提取链接和标签
                note.update(self._extract_links_and_tags(content))
                
                # 提取关键词
                note.update(self._extract_keywords(content))
                
                notes.append(note)
                
            except Exception as e:
                print(f"读取文件失败 {md_file}: {e}")
                continue
        
        return notes
    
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
            "status": front_matter.get("status", "")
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
        """提取关键词（简单实现）"""
        # 清理内容
        clean_content = self._clean_content(content)
        
        # 中文分词（简单按标点分割）
        sentences = re.split(r'[。！？；;，,、]', clean_content)
        words = []
        
        for sentence in sentences:
            # 移除英文和数字，保留中文
            chinese_chars = re.findall(r'[\u4e00-\u9fa5]{2,}', sentence)
            words.extend(chinese_chars)
            
            # 提取英文单词（长度>3）
            english_words = re.findall(r'\b[a-zA-Z]{4,}\b', sentence)
            words.extend(english_words)
        
        # 统计词频
        word_freq = Counter(words)
        
        # 获取高频词（排除常见词）
        common_words = {"这个", "那个", "可以", "应该", "需要", "我们", "他们", "你们", "自己"}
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
    
    def _analyze_notes(self, notes: List[Dict]) -> Dict[str, Any]:
        """分析笔记集合"""
        analysis = {
            "total_notes": len(notes),
            "notes_by_directory": defaultdict(int),
            "notes_with_front_matter": 0,
            "notes_with_links": 0,
            "notes_with_tags": 0,
            "avg_note_size": 0,
            "avg_note_age_days": 0,
            "recent_notes": 0,
            "old_notes": 0,
            "keyword_index": defaultdict(list),
            "theme_clusters": defaultdict(list)
        }
        
        if not notes:
            return analysis
        
        total_size = 0
        total_age_days = 0
        now = datetime.now()
        
        for note in notes:
            # 按目录统计
            dir_name = note.get("parent_dir", "unknown")
            analysis["notes_by_directory"][dir_name] += 1
            
            # Front Matter 统计
            if note.get("has_front_matter"):
                analysis["notes_with_front_matter"] += 1
            
            # 链接统计
            if note.get("link_count", 0) > 0:
                analysis["notes_with_links"] += 1
            
            # 标签统计
            if note.get("tag_count", 0) > 0:
                analysis["notes_with_tags"] += 1
            
            # 大小统计
            total_size += note.get("size", 0)
            
            # 年龄统计
            modified_time = note.get("modified_time", now)
            age_days = (now - modified_time).days
            total_age_days += age_days
            
            if age_days <= 7:
                analysis["recent_notes"] += 1
            elif age_days >= 180:
                analysis["old_notes"] += 1
            
            # 建立关键词索引
            keywords = note.get("keywords", [])
            for keyword in keywords[:5]:  # 只索引前5个关键词
                analysis["keyword_index"][keyword].append({
                    "path": note["path"],
                    "name": note["name"],
                    "title": note.get("title", note["stem"])
                })
            
            # 按主题聚类（简单按父目录）
            analysis["theme_clusters"][dir_name].append(note["path"])
        
        # 计算平均值
        analysis["avg_note_size"] = total_size / len(notes)
        analysis["avg_note_age_days"] = total_age_days / len(notes)
        
        return analysis
    
    def _detect_suggestions(self, 
                           notes: List[Dict], 
                           analysis: Dict,
                           min_notes_for_group: int,
                           max_age_days: int) -> Dict[str, List[Dict]]:
        """检测各种建议"""
        suggestions = {
            "draftable_groups": [],      # 可成稿的笔记群
            "connectable_isolated": [],  # 可连接的孤立笔记
            "reviewable_old": [],        # 该回顾的旧笔记
            "mergeable_fragments": [],   # 待清理的碎片
            "fillable_gaps": []          # 待补充的空白
        }
        
        now = datetime.now()
        
        # 1. 检测可成稿的笔记群（同一主题，无 MOC 索引）
        suggestions["draftable_groups"] = self._find_draftable_groups(
            notes, analysis, min_notes_for_group
        )
        
        # 2. 检测可连接的孤立笔记（有共同关键词但无链接）
        suggestions["connectable_isolated"] = self._find_connectable_notes(
            notes, analysis
        )
        
        # 3. 检测该回顾的旧笔记（6个月以上未修改的重要笔记）
        suggestions["reviewable_old"] = self._find_old_notes_to_review(
            notes, max_age_days
        )
        
        # 4. 检测待清理的碎片（GetNotes 中单句笔记，可合并）
        suggestions["mergeable_fragments"] = self._find_mergeable_fragments(notes)
        
        # 5. 检测待补充的空白（MOC 中提到的主题但无对应笔记）
        suggestions["fillable_gaps"] = self._find_fillable_gaps(notes, analysis)
        
        return suggestions
    
    def _find_draftable_groups(self, 
                              notes: List[Dict], 
                              analysis: Dict,
                              min_notes: int) -> List[Dict]:
        """查找可成稿的笔记群"""
        groups = []
        
        # 按关键词聚类
        keyword_index = analysis.get("keyword_index", {})
        
        for keyword, note_list in keyword_index.items():
            if len(note_list) >= min_notes:
                # 检查这些笔记是否有 MOC 索引
                has_moc = False
                for note_info in note_list:
                    note_path = note_info["path"]
                    # 查找是否有 MOC 文件链接到这个笔记
                    for note in notes:
                        if "MOC" in note["name"] or "地图" in note["name"]:
                            # 检查 MOC 是否链接到这个笔记
                            linked_notes = note.get("wikilinks", [])
                            note_name = Path(note_path).stem
                            if any(note_name in link for link in linked_notes):
                                has_moc = True
                                break
                    if has_moc:
                        break
                
                if not has_moc:
                    groups.append({
                        "keyword": keyword,
                        "notes": note_list,
                        "count": len(note_list),
                        "reason": f"找到 {len(note_list)} 篇关于 '{keyword}' 的笔记，但没有 MOC 索引"
                    })
        
        # 按目录聚类
        theme_clusters = analysis.get("theme_clusters", {})
        for theme, note_paths in theme_clusters.items():
            if len(note_paths) >= min_notes:
                # 获取笔记信息
                theme_notes = []
                for path in note_paths:
                    note = next((n for n in notes if n["path"] == path), None)
                    if note:
                        theme_notes.append({
                            "path": note["path"],
                            "name": note["name"],
                            "title": note.get("title", note["stem"])
                        })
                
                if theme_notes:
                    groups.append({
                        "keyword": theme,
                        "notes": theme_notes,
                        "count": len(theme_notes),
                        "reason": f"在 '{theme}' 目录下有 {len(theme_notes)} 篇相关笔记，可整理成稿"
                    })
        
        return groups[:10]  # 最多返回10个
    
    def _find_connectable_notes(self, notes: List[Dict], analysis: Dict) -> List[Dict]:
        """查找可连接的孤立笔记"""
        connections = []
        
        # 建立笔记索引
        note_by_path = {note["path"]: note for note in notes}
        
        # 对于每个笔记，查找有共同关键词但无链接的其他笔记
        for i, note1 in enumerate(notes):
            keywords1 = set(note1.get("keywords", []))
            if not keywords1:
                continue
            
            links1 = set(note1.get("wikilinks", []))
            
            for j, note2 in enumerate(notes[i+1:], i+1):
                if note1["path"] == note2["path"]:
                    continue
                
                keywords2 = set(note2.get("keywords", []))
                common_keywords = keywords1.intersection(keywords2)
                
                if common_keywords:
                    # 检查是否已有链接
                    links2 = set(note2.get("wikilinks", []))
                    note1_name = Path(note1["path"]).stem
                    note2_name = Path(note2["path"]).stem
                    
                    has_link = (any(note2_name in link for link in links1) or
                               any(note1_name in link for link in links2))
                    
                    if not has_link:
                        connections.append({
                            "note1": {
                                "path": note1["path"],
                                "name": note1["name"],
                                "title": note1.get("title", note1["stem"])
                            },
                            "note2": {
                                "path": note2["path"],
                                "name": note2["name"],
                                "title": note2.get("title", note2["stem"])
                            },
                            "common_keywords": list(common_keywords)[:3],
                            "reason": f"共享关键词：{', '.join(list(common_keywords)[:3])}"
                        })
        
        # 去重
        unique_connections = []
        seen_pairs = set()
        
        for conn in connections:
            pair_key = tuple(sorted([conn["note1"]["path"], conn["note2"]["path"]]))
            if pair_key not in seen_pairs:
                seen_pairs.add(pair_key)
                unique_connections.append(conn)
        
        return unique_connections[:20]  # 最多返回20个
    
    def _find_old_notes_to_review(self, notes: List[Dict], max_age_days: int) -> List[Dict]:
        """查找该回顾的旧笔记"""
        old_notes = []
        now = datetime.now()
        
        for note in notes:
            modified_time = note.get("modified_time", now)
            age_days = (now - modified_time).days
            
            if age_days >= max_age_days:
                # 判断重要性（基于大小、链接数、关键词数）
                importance_score = (
                    min(note.get("size", 0) / 1000, 10) +  # 大小（KB）
                    min(note.get("link_count", 0), 10) +   # 链接数
                    min(len(note.get("keywords", [])), 10) # 关键词数
                )
                
                if importance_score >= 5:  # 中等重要性以上
                    old_notes.append({
                        "path": note["path"],
                        "name": note["name"],
                        "title": note.get("title", note["stem"]),
                        "age_days": age_days,
                        "importance_score": importance_score,
                        "reason": f"已 {age_days} 天未修改，重要性评分：{importance_score:.1f}"
                    })
        
        # 按重要性排序
        old_notes.sort(key=lambda x: (x["importance_score"], x["age_days"]), reverse=True)
        return old_notes[:20]  # 最多返回20个
    
    def _find_mergeable_fragments(self, notes: List[Dict]) -> List[Dict]:
        """查找待清理的碎片（GetNotes 中单句笔记）"""
        fragments = []
        
        for note in notes:
            # 识别 GetNotes 笔记（通过路径或内容特征）
            if ("GetNotes" in note["path"] or "getnotes" in note["path"].lower()):
                # 检查是否为碎片（行数少、内容短）
                lines = note.get("lines", 0)
                content_length = len(note.get("content", ""))
                
                if lines <= 3 and content_length < 500:
                    # 提取关键词
                    keywords = note.get("keywords", [])
                    
                    fragments.append({
                        "path": note["path"],
                        "name": note["name"],
                        "content_preview": note.get("content", "")[:200],
                        "lines": lines,
                        "length": content_length,
                        "keywords": keywords[:3],
                        "reason": f"单句碎片笔记（{lines} 行，{content_length} 字符）"
                    })
        
        # 按关键词聚类
        keyword_groups = defaultdict(list)
        for frag in fragments:
            for keyword in frag.get("keywords", []):
                keyword_groups[keyword].append(frag)
        
        # 返回可合并的组
        merge_groups = []
        for keyword, frag_list in keyword_groups.items():
            if len(frag_list) >= 2:
                merge_groups.append({
                    "keyword": keyword,
                    "fragments": frag_list,
                    "count": len(frag_list),
                    "reason": f"找到 {len(frag_list)} 个关于 '{keyword}' 的碎片笔记，可合并"
                })
        
        return merge_groups[:10]  # 最多返回10组
    
    def _find_fillable_gaps(self, notes: List[Dict], analysis: Dict) -> List[Dict]:
        """查找待补充的空白（MOC 中提到的主题但无对应笔记）"""
        gaps = []
        
        # 查找所有 MOC 文件
        moc_notes = [note for note in notes 
                    if "MOC" in note["name"] or "地图" in note["name"] or "索引" in note["name"]]
        
        for moc_note in moc_notes:
            # 提取 MOC 中提到的所有双链
            mentioned_links = moc_note.get("wikilinks", [])
            
            for link in mentioned_links:
                # 检查是否有对应的笔记文件
                link_exists = False
                for note in notes:
                    note_stem = Path(note["path"]).stem
                    if link == note_stem or link in note["name"]:
                        link_exists = True
                        break
                
                if not link_exists:
                    # 这是一个缺失的笔记
                    gaps.append({
                        "moc_path": moc_note["path"],
                        "moc_name": moc_note["name"],
                        "missing_topic": link,
                        "reason": f"在 MOC '{moc_note['name']}' 中提到了 '{link}'，但没有对应的笔记文件"
                    })
        
        return gaps[:20]  # 最多返回20个
    
    def _generate_suggestion_report(self, 
                                   suggestions: Dict[str, List[Dict]], 
                                   analysis: Dict) -> str:
        """生成主动建议清单报告"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        total_suggestions = sum(len(v) for v in suggestions.values())
        
        report = f"""# 🚀 主动建议清单

**生成时间**：{timestamp}  
**扫描笔记数**：{analysis.get('total_notes', 0)}  
**发现建议数**：{total_suggestions}  
**知识库路径**：{self.vault_path}

---

## 📊 知识库概览

- **总笔记数**：{analysis.get('total_notes', 0)}
- **有 Front Matter 的笔记**：{analysis.get('notes_with_front_matter', 0)} ({analysis.get('notes_with_front_matter', 0)/max(analysis.get('total_notes', 1), 1)*100:.1f}%)
- **有链接的笔记**：{analysis.get('notes_with_links', 0)} ({analysis.get('notes_with_links', 0)/max(analysis.get('total_notes', 1), 1)*100:.1f}%)
- **有标签的笔记**：{analysis.get('notes_with_tags', 0)} ({analysis.get('notes_with_tags', 0)/max(analysis.get('total_notes', 1), 1)*100:.1f}%)
- **平均笔记大小**：{analysis.get('avg_note_size', 0):.0f} 字节
- **平均未修改天数**：{analysis.get('avg_note_age_days', 0):.1f} 天
- **近期笔记（7天内）**：{analysis.get('recent_notes', 0)}
- **陈旧笔记（180天以上）**：{analysis.get('old_notes', 0)}

---

## 🎯 建议清单

### 1. 📝 可成稿的笔记群（{len(suggestions['draftable_groups'])} 组）

这些笔记围绕同一主题，但没有统一的 MOC 索引，建议整理成完整文章：

"""
        
        if suggestions['draftable_groups']:
            for i, group in enumerate(suggestions['draftable_groups'], 1):
                report += f"\n#### {i}. {group['keyword']}（{group['count']} 篇笔记）\n\n"
                report += f"**理由**：{group['reason']}\n\n"
                report += "**相关笔记**：\n"
                for note in group['notes'][:5]:  # 最多显示5个
                    report += f"- [[{note['title']}]]（{note['path']}）\n"
                if len(group['notes']) > 5:
                    report += f"- ... 等 {len(group['notes'])} 篇笔记\n"
                report += "\n**建议行动**：创建 MOC 索引文件，将这些笔记整理成完整文章。\n"
        else:
            report += "未发现可成稿的笔记群。\n"
        
        report += f"""

### 2. 🔗 可连接的孤立笔记（{len(suggestions['connectable_isolated'])} 对）

这些笔记有共同关键词但未建立双链连接，建议添加链接：

"""
        
        if suggestions['connectable_isolated']:
            for i, conn in enumerate(suggestions['connectable_isolated'][:10], 1):  # 最多显示10个
                report += f"\n#### {i}. 连接建议\n\n"
                report += f"**笔记 A**：[[{conn['note1']['title']}]]（{conn['note1']['path']}）\n"
                report += f"**笔记 B**：[[{conn['note2']['title']}]]（{conn['note2']['path']}）\n"
                report += f"**共同关键词**：{', '.join(conn['common_keywords'])}\n"
                report += f"**理由**：{conn['reason']}\n"
                report += "\n**建议行动**：在任一笔记中添加 `[[{另一笔记标题}]]` 双链。\n"
        else:
            report += "未发现可连接的孤立笔记。\n"
        
        report += f"""

### 3. ⏰ 该回顾的旧笔记（{len(suggestions['reviewable_old'])} 篇）

这些笔记超过6个月未修改且较为重要，建议回顾更新：

"""
        
        if suggestions['reviewable_old']:
            for i, old_note in enumerate(suggestions['reviewable_old'][:10], 1):  # 最多显示10个
                report += f"\n#### {i}. [[{old_note['title']}]]\n\n"
                report += f"**路径**：{old_note['path']}\n"
                report += f"**未修改天数**：{old_note['age_days']} 天\n"
                report += f"**重要性评分**：{old_note['importance_score']:.1f}/30\n"
                report += f"**理由**：{old_note['reason']}\n"
                report += "\n**建议行动**：打开笔记回顾内容，更新信息或添加新思考。\n"
        else:
            report += "未发现需要回顾的旧笔记。\n"
        
        report += f"""

### 4. 🧩 待清理的碎片笔记（{len(suggestions['mergeable_fragments'])} 组）

这些 GetNotes 中的单句笔记可合并整理：

"""
        
        if suggestions['mergeable_fragments']:
            for i, group in enumerate(suggestions['mergeable_fragments'], 1):
                report += f"\n#### {i}. {group['keyword']}（{group['count']} 个碎片）\n\n"
                report += f"**理由**：{group['reason']}\n\n"
                report += "**碎片笔记**：\n"
                for frag in group['fragments'][:5]:  # 最多显示5个
                    report += f"- [[{frag['name']}]]：{frag['content_preview']}...\n"
                report += "\n**建议行动**：创建新笔记合并这些碎片，或添加到现有相关笔记中。\n"
        else:
            report += "未发现可合并的碎片笔记。\n"
        
        report += f"""

### 5. 🕳️ 待补充的空白主题（{len(suggestions['fillable_gaps'])} 个）

这些在 MOC 中提到的主题没有对应笔记，建议创建：

"""
        
        if suggestions['fillable_gaps']:
            for i, gap in enumerate(suggestions['fillable_gaps'][:10], 1):  # 最多显示10个
                report += f"\n#### {i}. {gap['missing_topic']}\n\n"
                report += f"**提及位置**：[[{Path(gap['moc_path']).stem}]]（{gap['moc_path']}）\n"
                report += f"**理由**：{gap['reason']}\n"
                report += "\n**建议行动**：创建新笔记 `{gap['missing_topic']}.md` 并链接回 MOC。\n"
        else:
            report += "未发现待补充的空白主题。\n"
        
        report += f"""

---

## 🎮 执行建议

### 优先级排序

1. **高优先级**：可成稿的笔记群（产出完整文章，价值最高）
2. **中优先级**：待补充的空白主题（完善知识结构）
3. **中优先级**：该回顾的旧笔记（保持知识新鲜度）
4. **低优先级**：可连接的孤立笔记（增强知识网络）
5. **低优先级**：待清理的碎片笔记（整理零散想法）

### 本周行动计划

建议选择1-2个高优先级任务开始执行：

1. **选择一组笔记群**，创建 MOC 索引并整理成文
2. **创建1-2个缺失笔记**，完善知识结构
3. **回顾2-3篇旧笔记**，更新关键信息

### 自动化提醒

建议设置每月一次的自动扫描，持续发现"该做但还没做"的事。

---

> 生成工具：Proactive Function (AI专属大脑 #5 "主动：主动来帮你")  
> 扫描时间：{timestamp}
"""
        
        return report


if __name__ == "__main__":
    # 测试代码
    config = {
        "base_path": "~/kb",
        "vault_path": "~/Documents/ObsidianVault"
    }
    
    proactive = ProactiveFunction(config)
    
    # 测试扫描
    result = proactive.execute(scan_depth=3, min_notes_for_group=3, max_age_days=180)
    print(json.dumps(result, indent=2, ensure_ascii=False))