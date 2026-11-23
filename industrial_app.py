"""Local synthetic industrial investigation and human-review demo."""
import asyncio
import os
import uuid
import streamlit as st
from industrial_mvp.investigation_graph import run_graph
from industrial_mvp.review import ReviewService
from industrial_mvp.chart import temperature_svg
from industrial_mvp.narrative import ExplanationError, explain_mock, select_observations_local
from industrial_mvp.report_export import export_snapshot
from industrial_mvp.monitor import read_alarm
from industrial_mvp.store import PostgresStore
from industrial_mvp.alarm_service import AlarmService
from datetime import datetime, timezone

DSN=os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial')
st.set_page_config(page_title='Synthetic pump investigation',layout='wide')
st.title('模拟泵组调查 / Synthetic pump investigation')
st.warning('全部数据与手册均为虚构。结果是调查线索，不是维修指令；身份仅作本地模拟，决定须由合格人员复核。')
st.caption('Local MQTT / TimescaleDB / MCP / LangGraph · optional local explanation')
def start_investigation(scenario,equipment,start,end):
    for key in ('industrial_report','industrial_review','industrial_request','industrial_task_result','industrial_explanation'):
        st.session_state.pop(key,None)
    try:
        report=asyncio.run(run_graph(scenario,equipment,start,end))
        service=ReviewService(DSN)
        try: service.save_report(report)
        finally: service.close()
        st.session_state['industrial_report']=report
        st.session_state['industrial_request']=str(uuid.uuid4())
    except Exception as exc:
        st.error('调查或保存失败，请检查本地服务和输入。 / Investigation or persistence failed: {}'.format(type(exc).__name__))

def show_alarm_history():
    st.subheader('模拟告警记录 / Synthetic alarm history')
    st.caption('后台服务每两秒检查模拟实时数据；告警保留在本地数据库。以下身份和规则均为虚构。')
    try:
        alarm_service=AlarmService(DSN)
        try:
            alarms=alarm_service.list_alarms()
            statuses=alarm_service.statuses()
            now=datetime.now(timezone.utc)
            if not statuses or any((now-item['checked_at']).total_seconds()>8 for item in statuses) or len(statuses)<3:
                st.warning('后台监控未运行或状态已过期，不能判断当前设备状态。请检查启动终端。')
            else:
                for item in statuses:
                    if item['status'] in ('insufficient','unavailable'):
                        st.warning('{}：数据不足或查询失败，不能判断；原因：{}'.format(item['equipment_id'],item['reason']))
                    if item['quality_findings']:
                        st.warning('{}：存在数据质量候选，请与设备告警分别核查。'.format(item['equipment_id']))
            if not alarms:
                st.info('暂无模拟告警记录。运行模拟数据发送脚本后，满足规则的告警会保存在这里。')
            reviewer=st.text_input('模拟查看人 / Simulated reviewer',value='demo-engineer')
            for item in alarms:
                current=next((x for x in statuses if x['equipment_id']==item['equipment_id']),None)
                current_usable=current and (now-current['checked_at']).total_seconds()<=8 and current['status']=='active'
                condition=('持续超温候选' if current_usable else '上次告警尚未确认恢复') if item['condition_status']=='active' else '已恢复'
                review={'pending':'待查看','acknowledged':'已查看'}[item['review_status']]
                st.markdown('**#{} · {} · {} · {}**'.format(item['alarm_id'],item['equipment_id'],condition,review))
                st.caption('触发 UTC：{} · 恢复 UTC：{} · 规则：{}'.format(item['triggered_at'],item['recovered_at'] or '尚未确认恢复',item['rule_version']))
                if item['condition_status']=='active' and not current_usable:
                    st.warning('当前状态不足以确认超温是否持续或已经恢复；保留上次告警记录。')
                a,b=st.columns(2)
                if a.button('打开调查 / Investigate',key='investigate-alarm-{}'.format(item['alarm_id'])):
                    start_investigation(item['scenario_id'],item['equipment_id'],item['window_start'].isoformat(),item['window_end_exclusive'].isoformat())
                    st.rerun()
                if item['review_status']=='pending' and b.button('标记已查看 / Acknowledge',key='ack-alarm-{}'.format(item['alarm_id'])):
                    try:
                        alarm_service.acknowledge(item['alarm_id'],reviewer)
                        st.rerun()
                    except ValueError:
                        st.error('请填写模拟查看人。')
                with st.expander('查看触发证据 / Trigger evidence #{}'.format(item['alarm_id'])):
                    st.json({'window_start':item['window_start'].isoformat(),'window_end_exclusive':item['window_end_exclusive'].isoformat(),'records':item['evidence']})
        finally:
            alarm_service.close()
    except Exception:
        st.warning('告警记录服务不可用；请运行最新启动脚本以准备数据库。')


if hasattr(st,'fragment'):
    st.fragment(run_every=2)(show_alarm_history)()
else:
    show_alarm_history()

st.subheader('模拟实时告警 / Synthetic live alarm')
st.caption('仅在本页面开启监控时每两秒查询一次；虚构规则：泵连续运行 6 秒且轴承温度 >80°C。不是通知系统或真实故障诊断。')
monitor_enabled=st.checkbox('开启页面内模拟监控 / Enable in-page monitoring',value=False)

def show_live_alarms():
    try:
        store=PostgresStore(DSN)
        try: statuses=[read_alarm(store,device) for device in ('P-101','P-102','P-103')]
        finally: store.close()
    except Exception:
        st.error('模拟数据服务不可用，请检查本地数据库。')
        return
    for item in statuses:
        state=item['status'];device=item['equipment_id']
        if state=='active':
            st.error('{}：模拟高温告警候选；连续 6 秒超过虚构阈值，需人工调查。'.format(device))
        elif state=='no_alarm':
            st.success('{}：该规则当前未触发；不代表设备一定健康。'.format(device))
        elif state=='not_running':
            st.info('{}：窗口内未持续运行，未按该规则判断。'.format(device))
        else:
            reason_labels={'no_temperature_or_state_data':'尚无温度或运行状态数据',
                           'missing_consecutive_samples':'尚未收齐连续 6 秒数据',
                           'data_not_fresh':'数据已过期或时间异常',
                           'quality_problem_affects_window':'规则窗口内存在数据质量问题',
                           'duplicate_sample_times':'存在重复时间样本',
                           'invalid_or_inconsistent_data':'数据格式或上下文不一致',
                           'data_query_failed':'数据服务查询失败'}
            reason=reason_labels.get(item.get('reason'),item.get('reason','未知'))
            st.warning('{}：数据不足、质量异常或服务不可用，不能判断。原因：{}'.format(device,reason))
        if item.get('latest_sample_at'):
            st.caption('最新共同样本：{} · 最新温度：{} °C'.format(item['latest_sample_at'],item.get('latest_temperature','未知')))
        if item.get('quality_findings'):
            st.caption('数据质量候选：{}'.format(', '.join(x['type'] for x in item['quality_findings'])))
        if item.get('evidence_ids'):
            with st.expander('{}：本次规则窗口和证据'.format(device)):
                st.json({'scenario_id':item['scenario_id'],'window_start':item.get('window_start'),
                         'window_end_exclusive':item.get('window_end_exclusive'),'rule_version':item['rule_version'],
                         'records':item['evidence_records'],'quality_findings':item['quality_findings']})
    st.caption('以上是即时窗口；后台告警记录另行保存，不发送通知。停止数据后会提示数据不足或过期。')

if monitor_enabled:
    if hasattr(st,'fragment'):
        st.fragment(run_every=2)(show_live_alarms)()
    else:
        st.warning('当前 Streamlit 不支持自动刷新；请升级至支持 fragment 的版本。')
        show_live_alarms()

with st.form('investigation'):
    a,b=st.columns(2)
    scenario=a.selectbox('模拟场景 / Scenario',['demo-v1-'+s for s in ('sustained','normal','jump','freeze','offline','insufficient')]+['sustained','normal','jump','freeze','offline','insufficient','live-alarm-v1'],format_func=lambda value: 'live / 模拟实时告警' if value=='live-alarm-v1' else value.replace('demo-v1-','demo / '))
    equipment=b.selectbox('设备 / Equipment',['P-101','P-102','P-103'])
    start=st.text_input('开始时间 / Start (UTC)',value='2026-01-01T00:00:00Z')
    end=st.text_input('结束时间，不含 / End exclusive (UTC)',value='2026-01-01T00:00:12Z')
    submitted=st.form_submit_button('开始调查 / Investigate')
if submitted:
    start_investigation(scenario,equipment,start,end)
report=st.session_state.get('industrial_report')
if report:
    current=st.session_state.get('industrial_review')
    st.subheader('调查报告 / Investigation report')
    st.caption('Investigation: {} · review: {}'.format(report['investigation_id'],current['decision'] if current else 'pending'))
    svg=temperature_svg(report['evidence_records'])
    if svg:
        st.caption('Temperature trend / UTC: {} to {}; gaps over 1.5 seconds are not connected.'.format(report['window_start'], report['window_end_exclusive']))
        st.image(svg)
    left, middle, right = st.columns(3)
    left.metric('设备 / Equipment', report['equipment_id'])
    middle.metric('数据记录 / Records', len(report['evidence_records']))
    review_labels={'pending':'待复核 / Pending','accepted':'已接受 / Accepted','modified':'已修改 / Modified','returned':'已退回 / Returned'}
    status=current['decision'] if current else report['review']['status']
    right.metric('复核 / Review', review_labels.get(status, status))
    st.caption('场景：{} · UTC 窗口：{} 至 {}（结束时间不含）'.format(report['scenario_id'],report['window_start'],report['window_end_exclusive']))

    st.markdown('**观察事实 / Observations**')
    if report['observations']:
        for observation in report['observations']:
            st.text(observation.get('text',''))
            st.caption('关联记录 / Referenced records: {}'.format(len(observation.get('evidence_ids',[]))))
    else:
        st.info('当前没有可展示的观察，请查看证据缺口和工具状态。 / No observations; inspect gaps and tool status.')

    st.markdown('**未确认假设 / Unconfirmed hypotheses**')
    if report['hypotheses']:
        st.warning('以下为待人工复核的线索，并非已确认根因。 / These are unconfirmed leads.')
        for hypothesis in report['hypotheses']:
            st.text(hypothesis.get('text',''))
            st.caption('支持记录：{} · 反对记录：{}'.format(len(hypothesis.get('supporting_evidence_ids',[])),len(hypothesis.get('contradicting_evidence_ids',[]))))
    else:
        st.info('没有生成设备异常假设；这不代表设备一定正常。 / No hypothesis does not prove normal operation.')

    st.markdown('**数据质量 / Data quality**')
    if report['data_quality']:
        for quality in report['data_quality']:
            flags=', '.join('{}: {}'.format(k,v) for k,v in quality.get('flags',{}).items()) or '—'
            missing=quality.get('missing_seconds')
            st.text('{} · 记录数: {} · 缺失秒数: {} · 质量标记: {}'.format(
                quality['metric'],quality['records'],missing if missing is not None else '未知',flags))
    else:
        st.info('未取得质量摘要。 / No quality summary available.')
    if report['quality_findings']:
        for finding in report['quality_findings']:
            st.warning('{}: {}'.format(finding.get('type','quality candidate'),finding.get('description','')))
        st.caption('数据质量候选不自动等于设备故障，可能需要进一步核查。')
    else:
        st.caption('未生成质量候选；这不证明数据完全可靠。 / No quality candidate does not guarantee trustworthy data.')

    st.markdown('**证据缺口 / Evidence gaps**')
    if report['gaps']:
        for gap in report['gaps']: st.text('• '+gap)
    else:
        st.caption('报告未列出缺口；仍需人工检查。 / No gaps listed; human review remains necessary.')
    st.markdown('**检查建议 / Recommendations**')
    for recommendation in report['recommendations']: st.text('• '+recommendation)

    st.markdown('**模拟维修记录 / Synthetic maintenance history**')
    history=report.get('work_order_context',{})
    history_labels={'ok':'有模拟记录 / Synthetic records found','no_records':'该设备没有模拟记录 / No device records',
                    'no_relevant_records':'所选历史窗口内无记录 / No records in history window','error':'查询失败 / Lookup failed'}
    st.text(history_labels.get(history.get('status'),'历史状态不可用 / History status unavailable'))
    if history.get('window_start') and history.get('window_end_exclusive'):
        st.caption('历史窗口：{} 至 {}（结束时间不含）'.format(history['window_start'],history['window_end_exclusive']))
    for item in report.get('work_order_evidence',[]):
        st.text('{} · {} · {}'.format(item.get('id',''),item.get('observed_at',''),item.get('observation','')))
    st.caption('历史记录和时间均为虚构，不能自动证明本次异常原因。')
    with st.expander('证据、手册和工具调用 / Evidence, manuals and tool trace'):
        st.json({'records':report['evidence_records'],'manuals':report['document_evidence'],'tool_trace':report['tool_trace'],
                 'observations':report['observations'],'hypotheses':report['hypotheses'],
                 'data_quality':report['data_quality'],'quality_findings':report['quality_findings'],
                 'history':{'context':history,'records':report.get('work_order_evidence',[])}})
    st.subheader('可选报告解读 / Optional explanation')
    st.caption('离线模拟是固定模板，不是大模型。本地模型需自行准备，仅在点击时选择报告中的观察；事实和缺口由程序复制自报告，模型可能遗漏内容。输出仅供人工核对。')
    with st.form('explanation'):
        provider=st.selectbox('解读方式 / Explanation provider',['离线模拟（非大模型）','本地 Ollama（需自备模型）'])
        model_name=st.text_input('本地模型名称 / Local model', value='qwen2.5:3b')
        explain=st.form_submit_button('生成解读 / Explain')
    if explain:
        st.session_state.pop('industrial_explanation',None)
        try:
            if provider=='离线模拟（非大模型）':
                st.session_state['industrial_explanation']=explain_mock(report)
            else:
                st.session_state['industrial_explanation']=select_observations_local(report,model_name)
        except ExplanationError as exc:
            st.error('解读不可用 / Explanation unavailable: {}'.format(str(exc)))
    explanation=st.session_state.get('industrial_explanation')
    if explanation:
        st.warning('此视图不确认根因；请核对完整报告、来源和缺口。 / Review the full report and sources.')
        if explanation.get('mode')=='report_fact_selection':
            st.markdown('**模型选中的已有观察 / Existing observations selected by the model**')
            for item in explanation['selected_observations']:
                st.text(item['text'])
                st.caption('观察 {} · 关联记录 {}'.format(item['observation_id'],len(item['evidence_ids'])))
            omitted=explanation['unselected_observation_count']
            if omitted:
                st.warning('模型未选择 {} 条观察；请在上方完整报告中逐条核查，不能据此忽略。'.format(omitted))
            else:
                st.caption('模型已选择本报告的全部观察；这不证明内容正确或证据充分。')
            st.caption('数据质量、待确认假设和缺口保持与原报告一致；适用手册可在上方证据区核对。')
        else:
            st.text(explanation['explanation'])
            for item in explanation['uncertainties']: st.text('• '+item)
            st.caption('固定模板，未使用大模型；引用及完整报告请在上方核对。')
        with st.expander('解读来源和详情 / Explanation details'):
            st.json(explanation)
    if not current:
        st.subheader('模拟人工复核 / Simulated human review')
        with st.form('review'):
            reviewer=st.text_input('模拟复核人 / Simulated reviewer',value='demo-engineer')
            decision=st.selectbox('决定 / Decision',['returned','accepted','modified'],format_func=lambda x:{'returned':'退回 / Return','accepted':'接受并创建模拟任务 / Accept and create mock task','modified':'修改并创建模拟任务 / Modify and create mock task'}[x])
            note=st.text_area('说明；修改时必填 / Note; required for modification')
            confirmed=st.form_submit_button('确认复核 / Confirm review')
        if confirmed:
            try:
                service=ReviewService(DSN)
                try: outcome=service.decide(report['investigation_id'],st.session_state['industrial_request'],decision,reviewer,note)
                finally: service.close()
                st.session_state['industrial_review']={**outcome,'reviewer':reviewer,'note':note}
                st.rerun()
            except Exception as exc:
                st.error('复核未保存 / Review not saved: {}'.format(str(exc)))
    else:
        st.success('模拟复核已记录 / Simulated review recorded: {}'.format(current['decision']))
        if current['task_id']:
            st.write('模拟任务 / Mock task: {}'.format(current['task_id']))
            if not st.session_state.get('industrial_task_result'):
                with st.form('task_result'):
                    result=st.text_area('模拟现场结果 / Synthetic outcome')
                    done=st.form_submit_button('完成模拟任务 / Complete mock task')
                if done:
                    try:
                        service=ReviewService(DSN)
                        try: service.complete_task(current['task_id'],result)
                        finally: service.close()
                        st.session_state['industrial_task_result']=result
                        st.rerun()
                    except Exception as exc:
                        st.error('任务未更新 / Task not updated: {}'.format(str(exc)))
            else:
                st.success('模拟任务已完成 / Mock task completed')
                st.text(st.session_state['industrial_task_result'])

    st.subheader('下载本次调查 / Download investigation')
    st.caption('文件包含生成时报告和当前浏览器会话中的模拟复核、任务结果及可选解读。会话信息不是数据库实时审计记录。')
    try:
        snapshot=export_snapshot(report,st.session_state.get('industrial_review'),
                                 st.session_state.get('industrial_task_result'),
                                 st.session_state.get('industrial_explanation'))
        st.download_button('下载合成调查 JSON / Download JSON',data=snapshot,
                           file_name='synthetic-investigation-{}.json'.format(report['investigation_id']),
                           mime='application/json')
    except (TypeError,ValueError):
        st.error('当前会话快照无法导出；原始报告仍可在证据区查看。 / Snapshot unavailable.')
