"""Read-only viewer of a saved synthetic ML experiment; no model inference."""
import json
from pathlib import Path

import streamlit as st

RESULTS = Path(__file__).resolve().parent / 'results'

st.set_page_config(page_title='合成异常检测实验', layout='wide')
st.title('合成异常检测实验 / Synthetic anomaly experiment')
st.warning('仅展示已保存的合成实验结果，不读取实时设备、不执行模型预测。模型未达接入标准，不能用于维修决策。')
run = st.selectbox('选择实验 / Experiment', ['第一轮：全部特征', '第二轮：验证集选特征', '第三轮：逐信号与配对对照', '第四轮：按工况建模'])
filename = {'第一轮：全部特征':'2026-11-21-experiment.json', '第二轮：验证集选特征':'2026-11-21-experiment-v2.json', '第三轮：逐信号与配对对照':'2026-11-21-experiment-v3.json', '第四轮：按工况建模':'2026-11-21-experiment-v4.json'}[run]
result_path = RESULTS / filename
try:
    data = json.loads(result_path.read_text(encoding='utf-8'))
except (OSError, ValueError):
    st.error('找不到实验结果，请先按照实验文档运行并保存结果。')
    st.stop()

if data.get('version') == 'synthetic-iforest-4.0':
    st.caption('第四轮：两种人为工况，按电流范围选择模型 · 每个窗口 {} 秒'.format(data['window_seconds']))
    st.warning('仅为合成实验；仅靠电流无法可靠识别所有新工况。合成验收未通过，未接入维修报告。')
    rows=[]
    for mode, scenarios in data['paired_by_mode_and_scenario'].items():
        for scenario, stat in scenarios.items():
            rows.append({'工况':mode,'注入场景':scenario,'配对响应事件':stat['detected_events'],'总事件':stat['total_events']})
    for row in rows:
        st.text('{} · {} · 配对响应事件：{} / {}'.format(row['工况'],row['注入场景'],row['配对响应事件'],row['总事件']))
    normal=data['summary']['ml']
    st.write('未注入设备异常窗口候选：{} / {}'.format(normal['normal_candidates'], normal['normal_windows']))
    st.write('人为未知电流范围的弃权窗口：{} / {}'.format(data['unknown_mode_abstentions'], data['unknown_mode_windows']))
    st.text('测试窗口状态：'+str(data['status_counts']))
    with st.expander('工况边界、门槛与局限'):
        st.json({'合成工况电流范围':data['synthetic_current_bands'],'验证门槛':data['synthetic_gate'],'限制':data['limitations']})
    st.stop()

if data.get('version') == 'synthetic-iforest-3.0':
    st.caption('第三轮：温度与振动分别建模 · 每个窗口 {} 秒'.format(data['window_seconds']))
    paired = data['paired_by_scenario']
    a,b,c = st.columns(3)
    a.metric('温度变化有配对响应的事件', '{}/{}'.format(paired['high_temp']['paired_events_detected'], paired['high_temp']['events_total']))
    b.metric('振动变化有配对响应的事件', '{}/{}'.format(paired['vibration_shift']['paired_events_detected'], paired['vibration_shift']['events_total']))
    c.metric('不可评估窗口', data['not_evaluable'])
    st.markdown('配对对照：使用相同设备、负载和随机波动，只改变模拟异常信号。此结果仅说明合成实验内的响应，不能证明真实因果关系。')
    normal=data['summary']['ml']
    st.write('常规未注入异常窗口的候选：{} / {}'.format(normal['normal_candidates'], normal['normal_windows']))
    ood=data['ood_high_load']
    st.error('人为构造的新高负载正常工况中，{} / {} 个窗口被标为候选。模型不能可靠区分新工况与故障。'.format(ood['candidates'], ood['windows']))
    st.markdown('**质量门控原因**')
    st.json(data['quality_reasons'])
    with st.expander('实验参数、配对记录与限制'):
        st.json({'阈值':data['thresholds'], '数据划分':data['split_counts'], '配对结果':paired, '限制':data['limitations']})
    st.stop()

st.caption('模型 {} · 阈值 {:.4f} · 窗口 {} 秒 · 数据和标签由项目合成'.format(data.get('model_version', data.get('version')), data['threshold'], data['window_seconds']))
rule, ml = data['summary']['rule'], data['summary']['ml']
a, b, c = st.columns(3)
a.metric('规则发现的异常事件', '{} / {}'.format(rule['events_detected'], len(rule['events'])))
b.metric('模型发现的异常事件', '{} / {}'.format(ml['events_detected'], len(ml['events'])))
c.metric('不可评估窗口', '{} / {}'.format(data['not_evaluable'], data.get('test_windows', data.get('window_counts', {}).get('test'))))
st.markdown('**同一批窗口的对照**')
for name,stats in (('规则',rule),('Isolation Forest',ml)):
    st.text('{} · 异常窗口命中: {} · 漏报: {} · 未注入异常窗口误报: {}'.format(
        name,stats['true_positive_windows'],stats['false_negative_windows'],stats['false_positive_windows']))
st.caption('异常窗口 {} 个；未注入设备异常窗口 {} 个。窗口来自少量合成轨迹，同一轨迹内并不独立。'.format(rule.get('eligible_anomaly_windows',rule.get('eligible_abnormal_windows')), rule['eligible_normal_windows']))
st.subheader('逐个注入事件')
model_events = {event['trajectory_id']:event for event in ml['events']}
for event in rule['events']:
    st.text('{} · {} · 规则: {} · 模型: {} · 规则延迟秒数: {}'.format(
        event['trajectory_id'],event['scenario'],event['detected'],
        model_events[event['trajectory_id']]['detected'],event['delay_seconds']))
if 'scenario_breakdown' in data:
    st.warning('第二轮只选用了 {}。事件时间上出现候选不等于模型识别了引入的异常信号，尤其不能据此声称识别振动偏移。'.format('、'.join(data['feature_names'])))
    st.markdown('**各场景注入前后的候选窗口数**')
    st.json(data['scenario_breakdown'])
st.subheader('不可评估的原因')
st.json(data['quality_reasons'])
st.caption('质量问题可能同时出现；原因计数不能在一般情况下直接相加。异常分数不是故障概率，也不能说明根因。')
with st.expander('训练设置与限制'):
    st.json({'训练轨迹、验证轨迹和测试轨迹':data['split_counts'], '训练窗口':data.get('train_windows', data.get('window_counts', {}).get('training')),
             '验证窗口':data.get('validation_windows', data.get('window_counts', {}).get('calibration')), '特征':data['feature_names'], '阈值选择':data['threshold_method'],
             '版本':data['versions'], '限制':data['limitations']})
