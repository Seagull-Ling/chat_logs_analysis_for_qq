import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import tempfile
import os
from io import BytesIO
import xlsxwriter

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import (
    parse_chat_records,
    get_time_set,
    get_people_say_set,
    get_hot_noun_counts,
    get_response_time_analysis,
    get_relationship_intimacy,
    get_personal_characteristics,
    get_message_type_analysis,
    get_message_trend_analysis
)

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

st.set_page_config(
    page_title="QQ群聊天记录分析",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

def save_uploaded_file(uploaded_file):
    if uploaded_file is not None:
        tfile = tempfile.NamedTemporaryFile(delete=False, suffix='.txt')
        tfile.write(uploaded_file.read())
        tfile.close()
        return tfile.name
    return None

def format_seconds(seconds):
    if seconds < 60:
        return f"{seconds:.1f}秒"
    elif seconds < 3600:
        return f"{seconds/60:.1f}分钟"
    elif seconds < 86400:
        return f"{seconds/3600:.1f}小时"
    else:
        return f"{seconds/86400:.1f}天"

def create_excel_download(all_data, filename="分析结果.xlsx"):
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output)
    
    for sheet_name, data in all_data.items():
        if isinstance(data, list) and len(data) > 0:
            worksheet = workbook.add_worksheet(sheet_name[:31])
            
            if isinstance(data[0], dict):
                if data:
                    headers = list(data[0].keys())
                    for col, header in enumerate(headers):
                        worksheet.write(0, col, header)
                    for row, item in enumerate(data, start=1):
                        for col, header in enumerate(headers):
                            worksheet.write(row, col, str(item.get(header, '')))
            elif isinstance(data[0], tuple):
                worksheet.write(0, 0, "项目")
                worksheet.write(0, 1, "数值")
                for row, (key, value) in enumerate(data, start=1):
                    worksheet.write(row, 0, str(key))
                    worksheet.write(row, 1, str(value))
    
    workbook.close()
    output.seek(0)
    return output

def main():
    st.sidebar.title("📊 QQ群聊天记录分析")
    
    uploaded_file = st.sidebar.file_uploader("上传聊天记录文件(.txt)", type=['txt'])
    
    records = None
    filename = None
    
    if uploaded_file is not None:
        file_path = save_uploaded_file(uploaded_file)
        try:
            records = parse_chat_records(file_path)
            filename = uploaded_file.name
            st.sidebar.success(f"✓ 成功加载 {len(records)} 条消息")
        except Exception as e:
            st.sidebar.error(f"解析失败: {e}")
        finally:
            if os.path.exists(file_path):
                os.unlink(file_path)
    
    if records is None or len(records) == 0:
        st.title("📊 QQ群聊天记录分析系统")
        st.markdown("""
        ### 使用说明：
        1. 从左侧上传QQ群导出的txt格式聊天记录文件
        2. 选择左侧菜单选择分析功能
        
        ### 支持的功能：
        - 🕐 时段活跃量分析
        - 👥 成员活跃量分析
        - 🔥 热点关键词分析
        - ⏱️ 响应时间分析
        - 💑 亲密度分析
        - 🗣️ 口头禅分析
        - 🏆 活跃排行榜
        - 📋 消息类型分析
        - 📈 消息趋势分析
        """)
        return
    
    menu_options = [
        "📊 总览",
        "🕐 时段活跃量",
        "👥 成员活跃量",
        "🔥 热点关键词",
        "⏱️ 响应时间分析",
        "💑 亲密度分析",
        "🗣️ 口头禅分析",
        "🏆 活跃排行榜",
        "📋 消息类型分析",
        "📈 消息趋势分析"
    ]
    
    selected_menu = st.sidebar.radio("选择分析功能", menu_options)
    
    all_data = {}
    
    if selected_menu == "📊 总览":
        show_overview(records, filename)
    
    elif selected_menu == "🕐 时段活跃量":
        show_time_analysis(records)
        all_data["时段活跃量"] = [(k, v) for k, v in get_time_set(records).items()]
    
    elif selected_menu == "👥 成员活跃量":
        show_people_analysis(records)
        all_data["成员活跃量"] = [(k, v) for k, v in sorted(get_people_say_set(records).items())]
    
    elif selected_menu == "🔥 热点关键词":
        show_hot_words(records)
        all_data["热点关键词"] = get_hot_noun_counts(records)
    
    elif selected_menu == "⏱️ 响应时间分析":
        data = show_response_time(records)
        all_data["响应时间分析"] = [
            {"指标": "平均响应时间", "值": format_seconds(data['avg_response_seconds'])},
            {"指标": "中位数响应时间", "值": format_seconds(data['median_response_seconds'])},
            {"指标": "快速响应(≤1分钟)", "值": data['fast_responses_count']},
            {"指标": "慢速响应(>1小时)", "值": data['slow_responses_count']}
        ]
    
    elif selected_menu == "💑 亲密度分析":
        data = show_intimacy(records)
        all_data["亲密度分析"] = [{"人物A": p1, "人物B": p2, "互动次数": cnt} for (p1, p2), cnt in data['interactions'][:20]]
    
    elif selected_menu == "🗣️ 口头禅分析":
        show_characteristics(records)
        all_data["口头禅分析"] = []
    
    elif selected_menu == "🏆 活跃排行榜":
        show_ranking(records)
        sorted_people = sorted(get_people_say_set(records).items(), key=lambda x: x[1], reverse=True)[:20]
        all_data["活跃排行榜"] = [{"排名": i+1, "群成员": k, "发言数": v} for i, (k, v) in enumerate(sorted_people)]
    
    elif selected_menu == "📋 消息类型分析":
        data = show_message_types(records)
        all_data["消息类型分析"] = [(k, v) for k, v in data['type_counts'].items()]
    
    elif selected_menu == "📈 消息趋势分析":
        data = show_trend(records)
        all_data["消息趋势分析"] = [(k, v) for k, v in data['daily_trend']]
    
    if all_data:
        excel_data = create_excel_download(all_data)
        st.sidebar.download_button(
            label="📥 导出Excel报告",
            data=excel_data,
            file_name=f"{filename.split('.')[0]}_分析结果.xlsx" if filename else "分析结果.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

def show_overview(records, filename):
    st.title("📊 聊天记录总览")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("总消息数", len(records))
    
    people_set = get_people_say_set(records)
    with col2:
        st.metric("参与人数", len(people_set))
    
    type_analysis = get_message_type_analysis(records)
    with col3:
        text_count = type_analysis['type_counts'].get('文本消息', 0)
        st.metric("文本消息数", text_count)
    
    trend_analysis = get_message_trend_analysis(records)
    with col4:
        st.metric("活跃天数", trend_analysis['total_days'])
    
    st.subheader("📈 快速统计")
    
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.write("**最活跃的5位成员：")
        sorted_people = sorted(people_set.items(), key=lambda x: x[1], reverse=True)[:5]
        for i, (name, count) in enumerate(sorted_people, 1):
            st.write(f"{i}. {name}: {count}条")
    
    with col_b:
        time_set = get_time_set(records)
        max_hour = max(time_set.items(), key=lambda x: x[1])
        st.write(f"**最活跃时段**：{max_hour[0]} ({max_hour[1]}条消息)")
        
        hot_words = get_hot_noun_counts(records, top_n=5)
        st.write("**热门关键词**：")
        for word, count in hot_words:
            st.write(f"- {word}: {count}次")

def show_time_analysis(records):
    st.title("🕐 时段活跃量分析")
    
    time_set = get_time_set(records)
    time_list = sorted(time_set.items(), key=lambda x: x[0])
    
    hours = [x[0] for x in time_list]
    counts = [x[1] for x in time_list]
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.subheader("📊 时段活跃分布图")
        fig, ax = plt.subplots(figsize=(12, 6))
        bars = ax.bar(hours, counts, color='#3498db', alpha=0.8)
        ax.set_xlabel('时段')
        ax.set_ylabel('消息数量')
        ax.set_title('一天内各时段活跃量分布')
        ax.set_xticks(range(0, 24, 2))
        ax.grid(axis='y', alpha=0.3)
        
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{int(height)}',
                    ha='center', va='bottom')
        
        st.pyplot(fig)
    
    with col2:
        st.subheader("📋 时段统计详情")
        df = pd.DataFrame(time_list, columns=['时段', '消息数'])
        df = df[df['消息数'] > 0].sort_values('消息数', ascending=False)
        st.dataframe(df, use_container_width=True)
    
    st.subheader("💡 分析结论")
    max_count = max(counts)
    max_hour = hours[counts.index(max_count)]
    total_messages = sum(counts)
    
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.metric("最高峰时段", max_hour)
    with col_b:
        st.metric("峰值消息数", max_count)
    with col_c:
        st.metric("总消息数", total_messages)

def show_people_analysis(records):
    st.title("👥 成员活跃量分析")
    
    people_set = get_people_say_set(records)
    sorted_people = sorted(people_set.items(), key=lambda x: x[1], reverse=True)
    
    top_n = st.slider("显示前N位成员", min_value=5, max_value=min(20, len(sorted_people)), value=10)
    
    top_people = sorted_people[:top_n]
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📊 成员活跃分布图")
        names = [x[0] for x in top_people]
        counts = [x[1] for x in top_people]
        
        fig, ax = plt.subplots(figsize=(10, 6))
        bars = ax.barh(range(len(names)), counts, color='#2ecc71', alpha=0.8)
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels(names)
        ax.set_xlabel('发言数量')
        ax.set_title('成员活跃量排行')
        ax.invert_yaxis()
        ax.grid(axis='x', alpha=0.3)
        
        for i, bar in enumerate(bars):
            width = bar.get_width()
            ax.text(width, bar.get_y() + bar.get_height()/2.,
                    f'{counts[i]}',
                    ha='left', va='center')
        
        st.pyplot(fig)
    
    with col2:
        st.subheader("📋 成员统计详情")
        df = pd.DataFrame(sorted_people, columns=['成员', '发言数'])
        df['排名'] = range(1, len(df) + 1)
        df = df[['排名', '成员', '发言数']]
        st.dataframe(df.head(20), use_container_width=True)
    
    st.subheader("💡 统计信息")
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.metric("总参与人数", len(sorted_people))
    with col_b:
        st.metric("最活跃成员", sorted_people[0][0] if sorted_people else "无")
    with col_c:
        avg_messages = sum(people_set.values()) / len(people_set) if people_set else 0
        st.metric("人均发言数", f"{avg_messages:.1f}")

def show_hot_words(records):
    st.title("🔥 热点关键词分析")
    
    top_n = st.slider("显示前N个关键词", min_value=10, max_value=50, value=20)
    hot_words = get_hot_noun_counts(records, top_n=top_n)
    
    if not hot_words:
        st.warning("未分析到有效关键词")
        return
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.subheader("📊 关键词词频统计图")
        words = [x[0] for x in hot_words[:top_n]]
        counts = [x[1] for x in hot_words[:top_n]]
        
        fig, ax = plt.subplots(figsize=(12, 8))
        bars = ax.barh(range(len(words)), counts, color='#e74c3c', alpha=0.8)
        ax.set_yticks(range(len(words)))
        ax.set_yticklabels(words)
        ax.set_xlabel('出现次数')
        ax.set_title('热点关键词排行')
        ax.invert_yaxis()
        ax.grid(axis='x', alpha=0.3)
        
        for i, bar in enumerate(bars):
            width = bar.get_width()
            ax.text(width, bar.get_y() + bar.get_height()/2.,
                    f'{counts[i]}',
                    ha='left', va='center')
        
        st.pyplot(fig)
    
    with col2:
        st.subheader("📋 关键词详情")
        df = pd.DataFrame(hot_words, columns=['关键词', '出现次数'])
        df['排名'] = range(1, len(df) + 1)
        df = df[['排名', '关键词', '出现次数']]
        st.dataframe(df, use_container_width=True)
    
    st.subheader("💡 分析结论")
    if hot_words:
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.metric("最热关键词", hot_words[0][0])
        with col_b:
            st.metric("出现次数", hot_words[0][1])
        with col_c:
            st.metric("总关键词数", len(hot_words))

def show_response_time(records):
    st.title("⏱️ 响应时间分析")
    
    analysis = get_response_time_analysis(records)
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("平均响应时间", format_seconds(analysis['avg_response_seconds']))
    
    with col2:
        st.metric("中位数响应时间", format_seconds(analysis['median_response_seconds']))
    
    with col3:
        st.metric("快速响应(≤1分钟)", analysis['fast_responses_count'])
    
    with col4:
        st.metric("慢速响应(>1小时)", analysis['slow_responses_count'])
    
    st.subheader("📊 响应时间分布")
    
    intervals = analysis['response_intervals']
    if intervals:
        intervals_minutes = [x / 60 for x in intervals if x < 3600]
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        ax1 = axes[0]
        ax1.hist(intervals_minutes, bins=30, color='#9b59b6', alpha=0.7, edgecolor='black')
        ax1.set_xlabel('响应时间(分钟)')
        ax1.set_ylabel('次数')
        ax1.set_title('响应时间分布(1小时内)')
        ax1.grid(axis='y', alpha=0.3)
        
        categories = ['快速(≤1分钟)', '中等(1-60分钟)', '慢速(>1小时)']
        fast = analysis['fast_responses_count']
        medium = len(intervals) - fast - analysis['slow_responses_count']
        slow = analysis['slow_responses_count']
        
        ax2 = axes[1]
        colors = ['#2ecc71', '#f39c12', '#e74c3c']
        wedges, texts, autotexts = ax2.pie(
            [fast, max(medium, 0), slow],
            labels=categories,
            autopct='%1.1f%%',
            colors=colors,
            startangle=90
        )
        ax2.set_title('响应速度分布')
        
        st.pyplot(fig)
    
    st.subheader("💡 分析结论")
    st.write(f"- 群聊总消息数: {analysis['total_messages']} 条")
    if intervals:
        st.write(f"- 平均响应时间说明：如果消息间隔为 {format_seconds(analysis['avg_response_seconds'])}")
        st.write(f"- 中位数响应时间：{format_seconds(analysis['median_response_seconds'])}")
        if analysis['avg_response_seconds'] < 60:
            st.success("✅ 群聊活跃度很高，平均响应时间在1分钟以内！")
        elif analysis['avg_response_seconds'] < 300:
            st.info("ℹ️ 群聊活跃度良好，平均响应时间在5分钟以内。")
        else:
            st.warning("⚠️ 群聊响应时间较长，活跃度一般。")
    
    return analysis

def show_intimacy(records):
    st.title("💑 人物亲密度分析")
    
    analysis = get_relationship_intimacy(records)
    interactions = analysis['interactions']
    
    if not interactions:
        st.warning("未分析到明显的人物互动关系")
        return analysis
    
    top_n = st.slider("显示前N对互动关系", min_value=5, max_value=20, value=10)
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📊 人物互动关系图")
        top_interactions = interactions[:top_n]
        
        labels = [f"{p1}\n↔\n{p2}" for (p1, p2), cnt in top_interactions]
        counts = [cnt for (p1, p2), cnt in top_interactions]
        
        fig, ax = plt.subplots(figsize=(12, 6))
        bars = ax.bar(range(len(labels)), counts, color='#3498db', alpha=0.8)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=45, ha='right')
        ax.set_ylabel('互动次数')
        ax.set_title('人物互动亲密度排行')
        ax.grid(axis='y', alpha=0.3)
        
        for i, bar in enumerate(bars):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{counts[i]}',
                    ha='center', va='bottom')
        
        plt.tight_layout()
        st.pyplot(fig)
    
    with col2:
        st.subheader("📋 互动详情")
        df_data = []
        for i, ((p1, p2), cnt) in enumerate(interactions[:20], 1):
            df_data.append({
                '排名': i,
                '人物A': p1,
                '人物B': p2,
                '互动次数': cnt
            })
        df = pd.DataFrame(df_data)
        st.dataframe(df, use_container_width=True)
    
    st.subheader("💡 分析结论")
    col_a, col_b = st.columns(2)
    with col_a:
        st.metric("总互动次数", analysis['total_interactions'])
    with col_b:
        if interactions:
            (p1, p2), cnt = interactions[0]
            st.metric("最亲密关系", f"{p1} & {p2}")
    
    return analysis

def show_characteristics(records):
    st.title("🗣️ 人物口头禅/关注领域分析")
    
    analysis = get_personal_characteristics(records, top_n=10)
    person_words = analysis['person_words']
    
    if not person_words:
        st.warning("未分析到有效词汇")
        return analysis
    
    people_list = list(person_words.keys())
    selected_person = st.selectbox("选择群成员查看词汇", people_list)
    
    if selected_person:
        words = person_words[selected_person]
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.subheader(f"📊 {selected_person} 的高频词汇")
            if words:
                word_list = [w[0] for w in words]
                count_list = [w[1] for w in words]
                
                fig, ax = plt.subplots(figsize=(10, 6))
                bars = ax.barh(range(len(word_list)), count_list, color='#1abc9c', alpha=0.8)
                ax.set_yticks(range(len(word_list)))
                ax.set_yticklabels(word_list)
                ax.set_xlabel('使用次数')
                ax.set_title(f'{selected_person} 高频词汇排行')
                ax.invert_yaxis()
                ax.grid(axis='x', alpha=0.3)
                
                for i, bar in enumerate(bars):
                    width = bar.get_width()
                    ax.text(width, bar.get_y() + bar.get_height()/2.,
                            f'{count_list[i]}',
                            ha='left', va='center')
                
                st.pyplot(fig)
        
        with col2:
            st.subheader("📋 词汇详情")
            if words:
                df_data = []
                for i, (word, count) in enumerate(words, 1):
                    df_data.append({
                        '排名': i,
                        '词汇': str(word),
                        '使用次数': int(count)
                    })
                if df_data:
                    df = pd.DataFrame(df_data)
                    st.dataframe(df, use_container_width=True)
            else:
                st.info("暂无词汇数据")
    
    st.subheader("📋 所有成员词汇统计")
    all_stats = []
    for person, words in person_words.items():
        if words:
            total_words = sum(w[1] for w in words)
            top_word = words[0][0] if words else "无"
            all_stats.append({
                '成员': person,
                '总词汇数': total_words,
                '最常用词': top_word
            })
    
    if all_stats:
        df_stats = pd.DataFrame(all_stats)
        st.dataframe(df_stats, use_container_width=True)
    
    return analysis

def show_ranking(records):
    st.title("🏆 群员活跃排行榜")
    
    people_set = get_people_say_set(records)
    sorted_people = sorted(people_set.items(), key=lambda x: x[1], reverse=True)
    
    top_n = st.slider("显示前N位成员", min_value=5, max_value=min(30, len(sorted_people)), value=15)
    
    top_people = sorted_people[:top_n]
    
    col1, col2 = st.columns([3, 2])
    
    with col1:
        st.subheader("📊 活跃排行榜条形图")
        names = [x[0] for x in top_people]
        counts = [x[1] for x in top_people]
        
        fig, ax = plt.subplots(figsize=(12, 8))
        
        colors = plt.cm.RdYlGn(np.linspace(0.2, 0.8, len(names)))
        bars = ax.barh(range(len(names)), counts, color=colors, alpha=0.9)
        
        for i, bar in enumerate(bars):
            width = bar.get_width()
            rank = i + 1
            if rank == 1:
                ax.text(width * 0.01, bar.get_y() + bar.get_height()/2.,
                        f'🥇 {names[i]}',
                        ha='left', va='center', fontsize=12, fontweight='bold')
            elif rank == 2:
                ax.text(width * 0.01, bar.get_y() + bar.get_height()/2.,
                        f'🥈 {names[i]}',
                        ha='left', va='center', fontsize=11)
            elif rank == 3:
                ax.text(width * 0.01, bar.get_y() + bar.get_height()/2.,
                        f'🥉 {names[i]}',
                        ha='left', va='center', fontsize=11)
            else:
                ax.text(width * 0.01, bar.get_y() + bar.get_height()/2.,
                        f'{rank}. {names[i]}',
                        ha='left', va='center')
            
            ax.text(width, bar.get_y() + bar.get_height()/2.,
                    f'{counts[i]}条',
                    ha='right', va='center', fontweight='bold')
        
        ax.set_yticks([])
        ax.set_xlabel('发言数量')
        ax.set_title('群员活跃排行榜')
        ax.invert_yaxis()
        ax.grid(axis='x', alpha=0.3)
        
        st.pyplot(fig)
    
    with col2:
        st.subheader("📋 排行榜详情")
        
        df_data = []
        for i, (name, count) in enumerate(top_people, 1):
            medal = ""
            if i == 1:
                medal = "🥇"
            elif i == 2:
                medal = "🥈"
            elif i == 3:
                medal = "🥉"
            
            df_data.append({
                '排名': f"{medal} {i}",
                '群成员': str(name),
                '发言数': int(count)
            })
        
        if df_data:
            df = pd.DataFrame(df_data)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("暂无数据")
    
    st.subheader("💡 统计摘要")
    col_a, col_b, col_c, col_d = st.columns(4)
    
    with col_a:
        st.metric("🏆 冠军", sorted_people[0][0] if sorted_people else "无")
    with col_b:
        st.metric("冠军发言数", sorted_people[0][1] if sorted_people else 0)
    with col_c:
        total = sum(people_set.values())
        st.metric("总发言数", total)
    with col_d:
        st.metric("参与人数", len(people_set))
    
    if len(sorted_people) >= 3:
        st.subheader("🏅 前三名特写")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.info(f"**🥇 第一名**\n\n**{sorted_people[0][0]}**\n\n发言: {sorted_people[0][1]} 条")
        
        with col2:
            st.success(f"**🥈 第二名**\n\n**{sorted_people[1][0]}**\n\n发言: {sorted_people[1][1]} 条")
        
        with col3:
            st.warning(f"**🥉 第三名**\n\n**{sorted_people[2][0]}**\n\n发言: {sorted_people[2][1]} 条")
    
    return sorted_people

def show_message_types(records):
    st.title("📋 消息类型分析")
    
    analysis = get_message_type_analysis(records)
    type_counts = analysis['type_counts']
    total = analysis['total_messages']
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📊 消息类型分布图")
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        
        ax1 = axes[0]
        colors = plt.cm.Set3(np.linspace(0, 1, len(type_counts)))
        wedges, texts, autotexts = ax1.pie(
            type_counts.values(),
            labels=type_counts.keys(),
            autopct='%1.1f%%',
            colors=colors,
            startangle=90,
            wedgeprops=dict(width=0.4, edgecolor='w')
        )
        ax1.set_title('消息类型环形图')
        
        ax2 = axes[1]
        bars = ax2.bar(type_counts.keys(), type_counts.values(), color=colors, alpha=0.8)
        ax2.set_xlabel('消息类型')
        ax2.set_ylabel('数量')
        ax2.set_title('消息类型柱状图')
        ax2.grid(axis='y', alpha=0.3)
        plt.setp(ax2.get_xticklabels(), rotation=45, ha='right')
        
        for i, bar in enumerate(bars):
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2., height,
                    f'{int(height)}',
                    ha='center', va='bottom')
        
        plt.tight_layout()
        st.pyplot(fig)
    
    with col2:
        st.subheader("📋 类型统计详情")
        df_data = []
        for msg_type, count in type_counts.items():
            percentage = (count / total * 100) if total > 0 else 0
            df_data.append({
                '消息类型': msg_type,
                '数量': count,
                '占比': f"{percentage:.1f}%"
            })
        if df_data:
            df = pd.DataFrame(df_data)
            st.dataframe(df, use_container_width=True)
    
    st.subheader("💡 分析结论")
    col_a, col_b, col_c = st.columns(3)
    
    with col_a:
        max_type = max(type_counts.items(), key=lambda x: x[1])[0] if type_counts else "无"
        st.metric("最常用消息类型", max_type)
    with col_b:
        st.metric("总消息数", total)
    with col_c:
        type_count = len(type_counts)
        st.metric("消息类型数", type_count)
    
    if '文本消息' in type_counts:
        text_pct = type_counts['文本消息'] / total * 100 if total > 0 else 0
        if text_pct > 80:
            st.info(f"📝 文本消息占比 {text_pct:.1f}%，群聊以文字交流为主。")
        elif text_pct > 50:
            st.info(f"📝 文本消息占比 {text_pct:.1f}%，群聊交流方式较为活跃。")
    
    return analysis

def show_trend(records):
    st.title("📈 消息量趋势分析")
    
    analysis = get_message_trend_analysis(records)
    
    st.subheader("📊 消息量趋势图")
    
    daily_trend = analysis['daily_trend']
    
    if daily_trend:
        dates = [x[0] for x in daily_trend]
        counts = [x[1] for x in daily_trend]
        
        fig, ax = plt.subplots(figsize=(14, 6))
        ax.plot(dates, counts, marker='o', color='#3498db', linewidth=2, markersize=6)
        ax.fill_between(dates, counts, alpha=0.3, color='#3498db')
        ax.set_xlabel('日期')
        ax.set_ylabel('消息数量')
        ax.set_title('每日消息量趋势')
        ax.grid(True, alpha=0.3)
        
        if len(dates) > 10:
            step = len(dates) // 10
            ax.set_xticks(range(0, len(dates), step))
            ax.set_xticklabels(dates[::step], rotation=45, ha='right')
        else:
            plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
        
        plt.tight_layout()
        st.pyplot(fig)
    
    st.subheader("🔥 周活跃度热力图")
    
    heatmap_matrix = analysis['heatmap_matrix']
    weekday_names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
    hour_labels = [f'{h}时' for h in range(24)]
    
    fig, ax = plt.subplots(figsize=(14, 6))
    im = ax.imshow(heatmap_matrix, cmap='YlOrRd', aspect='auto')
    
    ax.set_yticks(range(7))
    ax.set_yticklabels(weekday_names)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xticklabels(hour_labels[::2])
    ax.set_xlabel('时段')
    ax.set_ylabel('星期')
    ax.set_title('周活跃度热力图（颜色越深表示越活跃）')
    
    cbar = plt.colorbar(im)
    cbar.set_label('消息数量')
    
    plt.tight_layout()
    st.pyplot(fig)
    
    st.subheader("📋 详细统计")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**周内消息分布：")
        weekly_dist = analysis['weekly_distribution']
        df_weekly = pd.DataFrame([
            {'星期': k, '消息数': v}
            for k, v in weekly_dist.items()
        ])
        if not df_weekly.empty:
            st.dataframe(df_weekly, use_container_width=True)
    
    with col2:
        st.write("**月度消息分布：")
        monthly_trend = analysis['monthly_trend']
        if monthly_trend:
            df_monthly = pd.DataFrame([
                {'月份': k, '消息数': v}
                for k, v in monthly_trend
            ])
            if not df_monthly.empty:
                st.dataframe(df_monthly, use_container_width=True)
    
    st.subheader("💡 分析结论")
    col_a, col_b, col_c = st.columns(3)
    
    with col_a:
        st.metric("活跃天数", analysis['total_days'])
    with col_b:
        if daily_trend:
            max_day = max(daily_trend, key=lambda x: x[1])
            st.metric("最活跃日期", max_day[0])
    with col_c:
        if daily_trend:
            max_count = max(x[1] for x in daily_trend)
            st.metric("峰值消息数", max_count)
    
    weekly_dist = analysis['weekly_distribution']
    max_weekday = max(weekly_dist.items(), key=lambda x: x[1])
    st.write(f"**一周内最活跃的是：{max_weekday[0]}（{max_weekday[1]}条消息）")
    
    return analysis

if __name__ == "__main__":
    main()
