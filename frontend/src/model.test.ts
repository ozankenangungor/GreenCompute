import {describe,it,expect} from 'vitest';
import {validateTask,boundary,time} from './model';
const t={name:'Backup',duration_slots:2,deadline_slot:4,power_w:100};
describe('task model',()=>{
 it('accepts valid input',()=>expect(validateTask(t)).toBeNull());
 it('rejects insufficient deadline',()=>expect(validateTask({...t,deadline_slot:1})).not.toBeNull());
 it('rejects fractional duration',()=>expect(validateTask({...t,duration_slots:1.5})).not.toBeNull());
 it('rejects zero power',()=>expect(validateTask({...t,power_w:0})).not.toBeNull());
 it('preserves next day midnight',()=>expect(boundary('2026-11-15T00:00:00+00:00',48)).toBe('11-16 00:00 UTC'));
 it('formats times with horizon offset',()=>expect(time('2026-11-15T08:30:00+00:00',3)).toBe('10:00'));
});
import {forecastProfile,profileKey,isArchivedForecast,profileDescription} from './model';
const replayDay={date:'2026-11-01',actual:Array(48).fill(300),daily_naive:Array(48).fill(200),weekly_naive:Array(48).fill(220),ml:Array(48).fill(100)};
describe('archived forecast model',()=>{
 it('uses only selected prediction, not actual values',()=>{const p=forecastProfile(replayDay,'ml');expect(p.intensities).toEqual(Array(48).fill(100));expect(isArchivedForecast(p)).toBe(true);expect(profileDescription(p)).toContain('not live');});
 it('keeps archived prediction distinct from historical actual for same UTC date',()=>{const p=forecastProfile(replayDay,'daily_naive');expect(profileKey(p)).not.toBe(profileKey({...p,kind:'historical_actual_estimate'}));});
 it('rejects incomplete and invalid intensity arrays',()=>{expect(()=>forecastProfile({...replayDay,ml:[1]},'ml')).toThrow();expect(()=>forecastProfile({...replayDay,ml:Array(48).fill(-1)},'ml')).toThrow();});
});

import {profileRegion,profileUnit,emissionsUnit} from './model';
describe('regional profile metadata',()=>{
 it('preserves archived GB defaults and avoids merging profiles from different grids',()=>{
  const gb=forecastProfile(replayDay,'ml');
  const tr={...gb,region:'TR' as const,unit:'gCO₂eq/kWh',data_resolution_minutes:60};
  expect(profileRegion(gb)).toBe('GB');
  expect(profileUnit(gb)).toBe('gCO₂/kWh');
  expect(profileUnit(tr)).toBe('gCO₂eq/kWh');
  expect(emissionsUnit(tr)).toBe('CO₂eq');
  expect(profileDescription(tr)).toContain('Türkiye');
  expect(profileKey(gb)).not.toBe(profileKey(tr));
 });
});
