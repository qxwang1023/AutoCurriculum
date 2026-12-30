/* Independent integer check for one action already taken. This file never selects a thrust. */
function altitudeClearance(row) {
  "use strict";
  function limits([h,v,f],left) {
    const rise=v*(v-1)/2;
    const boundary=v<0?v*(v+1)/2:40-rise;
    const blocked=v<0?h<boundary:h>boundary;
    const x=Math.min(f+2,left-v+1);
    const q=h+rise;
    // All values here are small exact integers. Round the square root up by integer comparison.
    let s=1;
    if (!blocked) while(s*s<4*q) ++s;
    const time=blocked?null:s+v-1, fuel=blocked?null:s-2;
    const clearance=x<0?null:Math.floor(x*x/4)-q;
    const possible=!blocked && left>=time && f>=fuel;
    if (possible!==(!blocked && clearance!==null && clearance>=0)) throw new Error("duration and altitude");
    return {time,fuel,boundary,blocked,x,q,clearance,possible,within:blocked||left<time?null:fuel};
  }
  const {before,action,after,left,end}=row;
  const pre=limits(before,left);
  const [h,v,f]=before, [y,u,g]=after;
  const airborne=y>0 && y<=40;
  const post=airborne?limits(after,left-1):null;
  if (left<1 || left>24 || !Number.isInteger(action) || action<0 || action>Math.min(2,f)
      || u!==v+action-1 || y!==Math.max(0,h+u) || g!==f-action
      || (pre.possible!==Boolean(row.viable)) || pre.within!==row.need
      || (end?null:post.within)!==row.next_need) throw new Error("altitude reconstruction");
  const outcome=y===0?(u===-1?"soft":"crash"):y>40?"escape":left===1?"timeout":"";
  const keeps=outcome?outcome==="soft":post.possible;
  if ((end||"")!==outcome || keeps!==row.keeps || (pre.possible&&!keeps)!==row.lost) {
    throw new Error("different viability boundary");
  }
  const charge=pre.possible?[0,Math.floor(pre.x/2)+v,pre.x+2*v][action]:null;
  if (pre.possible && (charge<0 || (post && (post.x!==pre.x-action ||
      post.clearance!==pre.clearance-charge)))) throw new Error("different altitude consumption");
  let barrier=null,needTime=null,needFuel=null;
  if (row.lost) {
    if (!airborne) barrier=!y?"contact":"ceiling";
    else if (post.blocked) barrier=u<0?"braking":"climb";
    else {
      needTime=Math.max(0,post.time-left+1);
      needFuel=Math.max(0,post.fuel-g);
      if (!(needTime||needFuel) || charge<=pre.clearance) throw new Error("lost margin");
      barrier=needTime&&needFuel?"both":needTime?"time":"fuel";
    }
  }
  return {pre,post,charge,barrier,needTime,needFuel};
}
