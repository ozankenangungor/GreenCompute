export type Task = {id:string;name:string;duration_slots:number;deadline_slot:number;power_w:number};
export type TaskInput=Omit<Task,'id'>;
export type Profile={label:string;start_utc:string;kind:string;source:string;intensities:number[];retrieved_at:string|null};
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
