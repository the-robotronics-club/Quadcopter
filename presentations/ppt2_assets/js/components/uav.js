/* =====================================================================
   UAV: top-view quadrotor drawing. Front is +x (to the right).
   AX.uav({ ducts, lidar, camera }) returns an SVG <g> string drawn in a
   220 × 220 box centred on the origin; scale it with a transform.
   ===================================================================== */
(function (AX) {
  "use strict";
  const ARM = 54;
  const CORNERS = [[-ARM, -ARM], [ARM, -ARM], [-ARM, ARM], [ARM, ARM]];

  AX.uav = function (o = {}) {
    const ducts = o.ducts !== false, lidar = o.lidar !== false, camera = o.camera !== false;
    const rotors = CORNERS.map(([x, y], i) => `<g transform="translate(${x} ${y})">
        ${ducts ? `<circle r="40" fill="rgba(134,207,63,.13)" stroke="#26302a" stroke-width="3.5"/>
        <circle r="34" fill="none" stroke="#86cf3f" stroke-width="4"/>` :
        `<circle r="36" fill="rgba(134,207,63,.14)" stroke="#86cf3f" stroke-width="5"/>`}
        <circle r="8.5" fill="#26302a"/>
        <g class="prop" style="animation-direction:${i === 1 || i === 2 ? "reverse" : "normal"}">
          <rect x="-30" y="-4" width="60" height="8" rx="4" fill="#dfe6db"/>
          <rect x="-4" y="-30" width="8" height="60" rx="4" fill="#dfe6db" opacity=".35"/></g></g>`).join("");
    return `<g class="uav">
      <g stroke="#26302a" stroke-width="11" stroke-linecap="round"><path d="M-${ARM} -${ARM} L${ARM} ${ARM} M-${ARM} ${ARM} L${ARM} -${ARM}"/></g>
      ${rotors}
      <rect x="-38" y="-27" width="76" height="54" rx="16" fill="#1d261f"/>
      ${camera ? `<rect x="30" y="-11" width="20" height="22" rx="5" fill="#111912" stroke="#3b78c9" stroke-width="3"/>
      <circle cx="44" cy="0" r="4.5" fill="#3b78c9"/>` : ""}
      ${lidar ? `<circle r="18" fill="#111912" stroke="#3a8a17" stroke-width="4"/>
      <g class="head"><circle r="10" fill="#26302a"/><rect x="2" y="-3" width="13" height="6" rx="3" fill="#86cf3f"/></g>` :
        `<rect x="-22" y="-13" width="38" height="26" rx="8" fill="#86cf3f"/>`}
      <circle class="nav" cx="-34" cy="-22" r="4" fill="#e2622a"/><circle class="nav" cx="-34" cy="22" r="4" fill="#86cf3f"/>
    </g>`;
  };

  // A complete <svg> holding one drone, for use outside other figures.
  AX.uavSvg = (o = {}) => `<svg viewBox="-110 -110 220 220" aria-hidden="true">${AX.uav(o)}</svg>`;
})(window.AX);
