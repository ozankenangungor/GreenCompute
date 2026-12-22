import {useState} from 'react';
import {type ForecastReport,type ForecastMethod,type Profile,forecastNames,forecastProfile,policyNames,num} from './model';
const methods:ForecastMethod[]=['daily_naive','weekly_naive','ml'];

export default function Forecast({report,onUse,busy}:{report:ForecastReport,onUse:(p:Profile)=>void,busy:boolean}){
 const [method,setMethod]=useState<ForecastMethod>('ml');
 const [date,setDate]=useState(report.test_days[0].date);
 const tr=report.region==='TR',unit=report.unit??'gCO₂/kWh';
 const day=report.test_days.find(d=>d.date===date)??report.test_days[0];
 const top=Math.max(100,...day.actual,...day[method]);
 const overall=report.scheduling.summaries.filter(s=>s.period==='all'&&s.load_pct===null);
 const currentMae=day.actual.reduce((sum,v,i)=>sum+Math.abs(v-day[method][i]),0)/48;
 const best=methods.reduce((a,b)=>report.test_metrics[a].mae<=report.test_metrics[b].mae?a:b);
 return <>
 <section className="panel"><div className="panel-head"><div><h2>Day-ahead forecast evaluation</h2><p>{report.data_observations.toLocaleString('en-GB')} archived {tr?'hourly':'half-hour'} records · {report.test_days.length} held-out days</p></div><span className="tag">Offline ML prototype</span></div><p className="note">Historical replay on {tr?'Türkiye data, with a fixed model and a one-hour availability buffer. Hourly values are repeated in the half-hour scheduling slots.':'GB data, with a fixed model and a 30-minute availability buffer.'} It is not a live forecast or a measured emissions reduction.</p>
 <div className="table-wrap"><table><thead><tr><th>Forecast method</th><th>Validation MAE</th><th>Test MAE</th><th>Test RMSE</th><th>Test MAE (0–6h)</th></tr></thead><tbody>{methods.map(m=><tr key={m} className={m===best?'highlight':''}><td><b>{forecastNames[m]}</b>{m===best?' · lowest test MAE':''}</td><td>{num(report.validation_metrics[m].mae,2)}</td><td>{num(report.test_metrics[m].mae,2)}</td><td>{num(report.test_metrics[m].rmse,2)}</td><td>{num(report.test_metrics[m].mae_0_6h,2)}</td></tr>)}</tbody></table></div>
 <p className="foot">Units: {unit}. Lower error is better. Validation: {report.splits.validation_start??"2026-10-01"} to {report.splits.validation_end_exclusive??"2026-11-01"} (exclusive); test: {report.splits.test_start} to {report.test_days.at(-1)!.date} UTC. The best test score is descriptive, not used to retune the model.</p></section>
 <section className="panel"><div className="panel-head"><div><h2>Forecast vs. actual estimate</h2><p>{day.date} UTC · MAE {num(currentMae,2)} {unit}</p></div><div className="buttons"><select aria-label="Archived forecast day" value={date} onChange={e=>setDate(e.target.value)}>{report.test_days.map(d=><option key={d.date}>{d.date}</option>)}</select><select aria-label="Forecast method" value={method} onChange={e=>setMethod(e.target.value as ForecastMethod)}>{methods.map(m=><option value={m} key={m}>{forecastNames[m]}</option>)}</select><button disabled={busy} className="primary" onClick={()=>onUse(forecastProfile(day,method,report))}>Use forecast in scheduler →</button></div></div>
 <div className="forecast-legend"><span><i className="actual-swatch"/> Later actual estimate</span><span><i className="pred-swatch"/> Selected forecast</span></div>
 <div className="chart forecast-chart"><div className="axis"><span>{top}</span><span>{Math.round(top/2)}</span><span>0</span></div><div className="plot"><div className="bars" role="img" aria-label="Forecast and later actual estimate by half-hour"><div className="gridline"/>{day.actual.map((v,i)=><div className="forecast-pair" key={i} title={`Slot ${i+1}: actual ${v}, forecast ${day[method][i]} ${unit}`}><i className="actual-swatch" style={{height:v/top*100+'%'}}/><i className="pred-swatch" style={{height:day[method][i]/top*100+'%'}}/></div>)}</div><div className="ticks">{['00:00','04:00','08:00','12:00','16:00','20:00','00:00'].map((t,i)=><span key={i}>{t}</span>)}</div></div></div>
 <p className="foot">Actual estimates are shown for retrospective evaluation only. The scheduler receives only the selected forecast values.</p></section>
 <section className="panel"><div className="panel-head"><div><h2>Scheduling impact on the held-out dates</h2><p>{report.scheduling.scenario_count} identical workload scenarios · {report.scheduling.run_count} policy runs</p></div></div>
 <div className="table-wrap"><table><thead><tr><th>Policy</th><th>Post-hoc {tr?"CO₂eq":"CO₂"} (g)</th><th>Reduction vs. EDF</th><th>Mean wait (min)</th><th>Misses</th></tr></thead><tbody>{overall.map(s=><tr key={s.policy} className={s.policy==='ca_ml'?'highlight':''}><td><b>{policyNames[s.policy]}</b></td><td>{num(s.total_emissions_g,2)}</td><td>{s.reduction_vs_edf_pct==null?'N/A':num(s.reduction_vs_edf_pct,2)+'%'}</td><td>{num(s.mean_wait_minutes)}</td><td>{s.deadline_misses}</td></tr>)}</tbody></table></div>
 <p className="foot">All schedules are scored against later actual estimates, never forecast values. Hindsight sees the complete day; it is a comparator, not an attainable forecast or proof of global optimality. Negative reductions mean higher estimated emissions than EDF.</p></section>
 </>;
}
