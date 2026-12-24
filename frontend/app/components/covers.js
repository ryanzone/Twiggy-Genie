// What is printed on the two covers. Plain 2D canvas drawing.

const DISHES = [["Mysore Masala Dosa", 343], ["Idli Sambar", 286], ["Lemon Rice", 228]]; // from the dataset

function board(context, width, height, fill, border) {
  context.fillStyle = fill;
  context.fillRect(0, 0, width, height);
  context.strokeStyle = border;
  context.lineWidth = 1;
  context.strokeRect(10.5, 10.5, width - 21, height - 21);
  context.strokeRect(15.5, 15.5, width - 31, height - 31);
}

export function paintMenu(context, width, height, css) {
  const sans = `${css("--sans")}, system-ui, sans-serif`;
  const mono = `${css("--mono")}, monospace`;
  board(context, width, height, css("--card"), css("--done"));
  context.textAlign = "center";
  context.textBaseline = "middle";

  // The middle block is 368px tall; keep it centred.
  let y = Math.max(40, (height - 368) / 2) + 18;
  context.fillStyle = css("--text");
  context.font = `500 ${width < 360 ? 26 : 32}px ${sans}`;
  for (const line of ["Food that fits your", "diet, allergies", "and budget"]) {
    context.fillText(line, width / 2, y);
    y += 40;
  }
  context.fillStyle = css("--soft");
  context.font = `15px ${sans}`;
  y += 4;
  for (const line of ["Tell Genie what you want. It builds", "the cart and asks before it orders."]) {
    context.fillText(line, width / 2, y);
    y += 22;
  }

  y += 28;
  context.font = `13px ${mono}`;
  for (const [name, price] of DISHES) {
    const left = Math.max(32, width / 2 - 150);
    const right = width - left;
    context.fillStyle = css("--text");
    context.textAlign = "left";
    context.fillText(name, left, y);
    context.textAlign = "right";
    context.fillText(`₹${price}`, right, y);
    context.strokeStyle = css("--done");
    context.setLineDash([2, 4]);
    context.beginPath();
    context.moveTo(left + context.measureText(name).width + 10, y + 4);
    context.lineTo(right - context.measureText(`₹${price}`).width - 10, y + 4);
    context.stroke();
    context.setLineDash([]);
    y += 28;
  }

  y += 16;
  context.fillStyle = css("--accent");
  context.beginPath();
  context.roundRect(width / 2 - 80, y, 160, 44, 8);
  context.fill();
  context.fillStyle = css("--on-accent");
  context.textAlign = "center";
  context.font = `500 15px ${sans}`;
  context.fillText("Open the menu", width / 2, y + 22);
}

export function paintBill(context, width, height, css) {
  board(context, width, height, css("--accent"), css("--on-accent"));
  context.fillStyle = css("--on-accent");
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.font = `500 24px ${css("--sans")}, system-ui, sans-serif`;
  context.fillText("Your bill", width / 2, height / 2);
}
