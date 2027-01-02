/** South African wall clock for the shell, independent of audit timestamps. */
export interface ShellClockReadout {
 time: string;
 date: string;
 fullDescription: string;
}

const timeZone = 'Africa/Johannesburg';

export function formatShellClock(now: Date, locale = 'en-ZA'): ShellClockReadout {
 const timeFormatter = new Intl.DateTimeFormat(locale,{timeZone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
 const timeParts = timeFormatter.formatToParts(now);
 const hour = timeParts.find(item=>item.type==='hour')?.value ?? '00';
 const minute = timeParts.find(item=>item.type==='minute')?.value ?? '00';
 const short = (options: Intl.DateTimeFormatOptions)=>
  new Intl.DateTimeFormat(locale,{...options,timeZone}).format(now).replace(/\.$/,'').toLocaleUpperCase(locale);
 const weekday = short({weekday:'short'});
 const day = new Intl.DateTimeFormat(locale,{timeZone,day:'2-digit'}).format(now);
 const month = short({month:'short'});
 const year = short({year:'numeric'});
 const fullDescription = new Intl.DateTimeFormat(locale,{
  weekday:'long',year:'numeric',month:'long',day:'numeric',
  timeZone,hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZoneName:'long'
 }).format(now);
 return {time:`${hour}:${minute}`,date:`${weekday} · ${day} ${month} ${year}`,fullDescription};
}

/** Recheck just after the next local minute boundary, without constant polling. */
export function msUntilNextClockMinute(timestampMs:number):number {
 const elapsed = ((timestampMs % 60000) + 60000) % 60000;
 return 60000 - elapsed + 35;
}
