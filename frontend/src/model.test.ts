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
