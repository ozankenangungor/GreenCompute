export type Task = {id:string;name:string;duration_slots:number;deadline_slot:number;power_w:number};
export type TaskInput=Omit<Task,'id'>;
export type Region = "GB" | "TR";
export type RegionInfo={id:Region;name:string;provider:string;configured:boolean};
export type Profile={region?:Region;unit?:string;data_resolution_minutes?:number;label:string;start_utc:string;kind:string;source:string;intensities:number[];retrieved_at:string|null};
export type Algorithm='fifo'|'edf'|'carbon_aware';
export type Metrics={emissions_g:number;energy_kwh:number;mean_wait_minutes:number;deadline_misses:number;on_time_pct:number;planning_us:number};
export type Plan={algorithm:Algorithm;placements:{task_id:string;start_slot:number;end_slot:number;carbon_units:number;on_time:boolean}[];metrics:Metrics};
export type Result={profile:Profile;tasks:Task[];comparison:{plans:Plan[];reduction_vs_edf_pct:number|null}};
export type Summary={load_pct:number;algorithm:Algorithm;trials:number;total_emissions_g:number;total_energy_kwh:number;deadline_misses:number;mean_wait_minutes:number;mean_planning_us:number;reduction_vs_edf_pct:number|null};
export type Experiment={source:string;methodology:string;scenario_count:number;run_count:number;summaries:Summary[];trials:unknown[]};
export const names:Record<Algorithm,string>={fifo:'FIFO',edf:'EDF',carbon_aware:'Carbon-aware'};
export const num=(v:number,d=1)=>v.toLocaleString('en-GB',{minimumFractionDigits:d,maximumFractionDigits:d});
export function boundary(start:string,slot:number){const d=new Date(new Date(start).getTime()+slot*30*60000);return d.toISOString().slice(5,10)+' '+d.toISOString().slice(11,16)+' UTC'}
export function time(start:string,slot:number){return new Date(new Date(start).getTime()+slot*30*60000).toISOString().slice(11,16)}
export function validateTask(t:TaskInput):string|null{
 if(!t.name.trim()||t.name.length>120)return 'Enter a task name (1–120 characters).';
 if(!Number.isInteger(t.duration_slots)||!Number.isInteger(t.deadline_slot)||t.duration_slots<1||t.deadline_slot>48||t.deadline_slot<t.duration_slots)return 'Duration and deadline must fit within 24 hours.';
 if(!Number.isInteger(t.power_w)||t.power_w<1||t.power_w>5000)return 'Power must be a whole number between 1 and 5000 W.';
 return null;
}

export type ForecastMethod = 'daily_naive' | 'weekly_naive' | 'ml';
export type ForecastDay = {date:string;actual:number[];daily_naive:number[];weekly_naive:number[];ml:number[]};
export type ForecastMetrics = {mae:number;rmse:number;mae_0_6h:number;mae_6_12h:number;mae_12_18h:number;mae_18_24h:number;observations:number};
export type ForecastSummary = {period:string;load_pct:number|null;policy:string;trials:number;total_emissions_g:number;total_energy_kwh:number;mean_wait_minutes:number;deadline_misses:number;reduction_vs_edf_pct:number|null;improved:number;tied:number;worsened:number};
export type ForecastReport = {region?:Region;unit?:string;data_resolution_minutes?:number;model:string;data_observations:number;description:string;source:string;splits:{test_start:string;test_end_exclusive:string;validation_start?:string;validation_end_exclusive?:string};test_metrics:Record<ForecastMethod,ForecastMetrics>;validation_metrics:Record<ForecastMethod,ForecastMetrics>;test_days:ForecastDay[];scheduling:{scenario_count:number;run_count:number;description:string;summaries:ForecastSummary[]}};
export const forecastNames:Record<ForecastMethod,string>={daily_naive:'Daily seasonal naive',weekly_naive:'Weekly seasonal naive',ml:'ML · gradient boosting'};
export const policyNames:Record<string,string>={fifo:'FIFO',edf:'EDF',ca_daily_naive:'CA · daily naive',ca_weekly_naive:'CA · weekly naive',ca_ml:'CA · ML',ca_oracle:'CA · hindsight'};
export function forecastProfile(day:ForecastDay,method:ForecastMethod,report?:ForecastReport):Profile{
 const values=day[method];
 if(!/^\d{4}-\d{2}-\d{2}$/.test(day.date)||values.length!==48||values.some(v=>!Number.isInteger(v)||v<0||v>5000))throw new Error('Invalid archived forecast profile.');
 const tr=report?.region==='TR';
 if(tr && values.some((v,i)=>v!==values[i^1]))throw new Error('Hourly predictions must have identical adjacent scheduling values.');
 return {region:tr?'TR':'GB',unit:tr?'gCO₂eq/kWh':'gCO₂/kWh',data_resolution_minutes:tr?60:30,label:day.date+' · '+forecastNames[method]+' replay',start_utc:day.date+'T00:00:00+00:00',kind:'archived_'+method+'_forecast',source:tr?'GreenCompute offline forecast replay · Electricity Maps Türkiye hourly values':'GreenCompute offline forecast replay · NESO GB national estimates · CC BY 4.0',intensities:[...values],retrieved_at:null};
}
export const isArchivedForecast=(p:Profile|null)=>p?.kind.startsWith('archived_')===true;
export const profileRegion=(p:Profile|null):Region=>p?.region??'GB';
export const profileUnit=(p:Profile|null)=>p?.unit??'gCO₂/kWh';
export const emissionsUnit=(p:Profile|null)=>profileRegion(p)==='TR'?'CO₂eq':'CO₂';
export const profileKey=(p:Profile)=>profileRegion(p)+'|'+p.kind+'|'+p.start_utc;
export function profileDescription(p:Profile|null){
 if(!p)return 'No profile selected';
 if(profileRegion(p)==='TR'&&isArchivedForecast(p))return 'Türkiye · archived hourly forecast replay · not live';
 if(profileRegion(p)==='TR')return (p.kind==='forecast'?'Türkiye · Electricity Maps forecast':'Türkiye · historical estimate')+' · hourly source values';
 if(p.kind==='forecast')return 'External NESO forecast · next 24 hours';
 if(isArchivedForecast(p))return 'Archived forecast replay · not live';
 return 'Historical actual estimate · Great Britain';
}
