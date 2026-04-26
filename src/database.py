#!/usr/bin/python
# -*- coding:utf-8 -*-

import re
import jieba.posseg as pseg
from datetime import datetime
from collections import defaultdict, Counter
import pandas as pd


def parse_chat_records(file_path):
    """
    解析聊天记录，返回结构化数据
    返回列表，每个元素是字典：{'datetime': datetime, 'sender': str, 'content': str, 'msg_type': str}
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    header_pattern = r'^(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2}:\d{2})\s+(.+?)$'
    lines = content.split('\n')
    
    records = []
    current_record = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        match = re.match(header_pattern, line)
        if match:
            if current_record:
                records.append(current_record)
            
            date_str = match.group(1)
            time_str = match.group(2)
            sender = match.group(3).strip()
            
            try:
                dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M:%S")
            except:
                try:
                    dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
                except:
                    continue
            
            current_record = {
                'datetime': dt,
                'sender': sender,
                'content': '',
                'msg_type': 'text'
            }
        elif current_record:
            current_record['content'] += (' ' + line) if current_record['content'] else line
    
    if current_record:
        records.append(current_record)
    
    for record in records:
        content = record['content'].strip()
        if '[表情]' in content or re.match(r'^/[a-zA-Z\u4e00-\u9fa5]+$', content):
            record['msg_type'] = 'emoji'
        elif '[图片]' in content:
            record['msg_type'] = 'image'
        elif '[文件]' in content or re.search(r'\.\w+$', content):
            if 'http' not in content:
                record['msg_type'] = 'file'
        elif 'http://' in content or 'https://' in content or 'www.' in content:
            record['msg_type'] = 'link'
        else:
            record['msg_type'] = 'text'
    
    return records


def get_time_list():
    time_list = []
    for i in range(0, 24):
        if i < 10:
            i = '0' + str(i)
        else:
            i = str(i)
        time_list.append(i)
    return time_list


def get_time_set(records):
    time_list = get_time_list()
    time_set = {}
    for i in time_list:
        time_set[i + 'h'] = 0
    
    for record in records:
        hour = record['datetime'].strftime('%H')
        key = hour + 'h'
        if key in time_set:
            time_set[key] += 1
    
    return time_set


def get_people_say_set(records):
    people_set = defaultdict(int)
    for record in records:
        people_set[record['sender']] += 1
    return dict(people_set)


def get_hot_noun_counts(records, top_n=50):
    all_content = ' '.join([r['content'] for r in records if r['msg_type'] == 'text'])
    
    seg_list = pseg.cut(all_content.strip())
    lists = []
    for w in seg_list:
        if w.flag in ["ns", "n", "nz", "nt"]:
            if len(w.word) >= 2:
                lists.append(w.word)
    
    word_counter = Counter(lists)
    word_tuple_sort = sorted(word_counter.items(), key=lambda e: e[1], reverse=True)
    
    return word_tuple_sort[:top_n]


def get_response_time_analysis(records):
    """
    计算群回复平均响应时间
    分析方法：按时间排序，计算相邻两条消息的时间差
    """
    if len(records) < 2:
        return {
            'avg_response_seconds': 0,
            'median_response_seconds': 0,
            'response_intervals': [],
            'fast_responses_count': 0,
            'slow_responses_count': 0
        }
    
    sorted_records = sorted(records, key=lambda x: x['datetime'])
    
    intervals = []
    for i in range(1, len(sorted_records)):
        delta = sorted_records[i]['datetime'] - sorted_records[i-1]['datetime']
        intervals.append(delta.total_seconds())
    
    if not intervals:
        return {
            'avg_response_seconds': 0,
            'median_response_seconds': 0,
            'response_intervals': [],
            'fast_responses_count': 0,
            'slow_responses_count': 0
        }
    
    avg_interval = sum(intervals) / len(intervals)
    
    sorted_intervals = sorted(intervals)
    n = len(sorted_intervals)
    if n % 2 == 0:
        median_interval = (sorted_intervals[n//2 - 1] + sorted_intervals[n//2]) / 2
    else:
        median_interval = sorted_intervals[n//2]
    
    fast_count = sum(1 for x in intervals if x <= 60)
    slow_count = sum(1 for x in intervals if x > 3600)
    
    return {
        'avg_response_seconds': avg_interval,
        'median_response_seconds': median_interval,
        'response_intervals': intervals,
        'fast_responses_count': fast_count,
        'slow_responses_count': slow_count,
        'total_messages': len(records)
    }


def get_relationship_intimacy(records):
    """
    分析人物之间的聊天亲密度
    计算方法：如果两个人在短时间内（如5分钟内）连续发言，认为他们有互动
    """
    time_threshold = 300
    
    sorted_records = sorted(records, key=lambda x: x['datetime'])
    
    interactions = defaultdict(int)
    
    for i in range(len(sorted_records) - 1):
        current = sorted_records[i]
        next_msg = sorted_records[i + 1]
        
        delta = (next_msg['datetime'] - current['datetime']).total_seconds()
        
        if delta <= time_threshold and current['sender'] != next_msg['sender']:
            pair = tuple(sorted([current['sender'], next_msg['sender']]))
            interactions[pair] += 1
    
    interaction_list = sorted(interactions.items(), key=lambda x: x[1], reverse=True)
    
    people = set()
    for (p1, p2), count in interaction_list:
        people.add(p1)
        people.add(p2)
    
    return {
        'interactions': interaction_list,
        'people_list': list(people),
        'total_interactions': sum(interactions.values())
    }


def get_personal_characteristics(records, top_n=10):
    """
    分析人物口头禅或者关注领域
    方法：统计每个人高频使用的词汇
    """
    person_words = defaultdict(lambda: defaultdict(int))
    
    for record in records:
        if record['msg_type'] != 'text':
            continue
        
        sender = record['sender']
        content = record['content']
        
        seg_list = pseg.cut(content)
        for w in seg_list:
            if w.flag in ["n", "v", "a", "ns", "nz", "nt"]:
                if len(w.word) >= 2:
                    person_words[sender][w.word] += 1
    
    person_top_words = {}
    for person, word_counts in person_words.items():
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
        person_top_words[person] = sorted_words[:top_n]
    
    sorted_people = sorted(person_top_words.items(), key=lambda x: sum(w[1] for w in x[1]), reverse=True)
    
    return {
        'person_words': dict(sorted_people),
        'total_people': len(person_top_words)
    }


def get_message_type_analysis(records):
    """
    分析消息类型分布
    """
    type_counter = Counter()
    for record in records:
        type_counter[record['msg_type']] += 1
    
    type_names = {
        'text': '文本消息',
        'emoji': '表情消息',
        'image': '图片消息',
        'file': '文件消息',
        'link': '链接消息'
    }
    
    result = {}
    for msg_type, count in type_counter.items():
        name = type_names.get(msg_type, msg_type)
        result[name] = count
    
    sorted_result = sorted(result.items(), key=lambda x: x[1], reverse=True)
    
    return {
        'type_counts': dict(sorted_result),
        'total_messages': len(records)
    }


def get_message_trend_analysis(records):
    """
    消息量趋势分析
    """
    date_counts = defaultdict(int)
    weekday_counts = defaultdict(int)
    month_counts = defaultdict(int)
    
    for record in records:
        dt = record['datetime']
        date_str = dt.strftime('%Y-%m-%d')
        weekday = dt.weekday()
        month_str = dt.strftime('%Y-%m')
        
        date_counts[date_str] += 1
        weekday_counts[weekday] += 1
        month_counts[month_str] += 1
    
    sorted_dates = sorted(date_counts.items(), key=lambda x: x[0])
    
    weekday_names = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
    weekday_result = {}
    for i in range(7):
        weekday_result[weekday_names[i]] = weekday_counts.get(i, 0)
    
    sorted_months = sorted(month_counts.items(), key=lambda x: x[0])
    
    heatmap_data = defaultdict(lambda: defaultdict(int))
    for record in records:
        dt = record['datetime']
        weekday = dt.weekday()
        hour = dt.hour
        heatmap_data[weekday][hour] += 1
    
    heatmap_matrix = []
    for weekday in range(7):
        row = []
        for hour in range(24):
            row.append(heatmap_data[weekday][hour])
        heatmap_matrix.append(row)
    
    return {
        'daily_trend': sorted_dates,
        'weekly_distribution': weekday_result,
        'monthly_trend': sorted_months,
        'heatmap_matrix': heatmap_matrix,
        'total_days': len(date_counts)
    }
