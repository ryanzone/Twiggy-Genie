// What is printed on the two leather covers: the Twiggy artwork plus a few words.
import darkArt from "../../assets/Twiggy-dark.svg";
import lightArt from "../../assets/Twiggy-light.svg";

const art = {}; // the two pictures, once loaded

// A canvas can only draw a picture that has finished loading.
function loadArt() {
  return Promise.all(Object.entries({ light: lightArt, dark: darkArt }).map(async ([theme, file]) => {
    const picture = new Image();
    picture.src = file.src;
    await picture.decode();
    art[theme] = picture;
  }));
}

// A leather cover with a stitched border.
function leather(context, width, height, css) {
  context.fillStyle = css("--leather");
  context.fillRect(0, 0, width, height);
  // Grain: many faint specks, in the same places every time.
  for (let i = 0; i < 2600; i += 1) {
    context.fillStyle = i % 2 ? "rgba(255,255,255,0.05)" : "rgba(0,0,0,0.12)";
    context.fillRect((i * 97.31) % width, (i * 53.77 + i * i * 0.013) % height, 2, 2);
  }
  // Light from the top left, shade towards the bottom right.
  const glow = context.createLinearGradient(0, 0, width, height);
  glow.addColorStop(0, "rgba(255,225,180,0.22)");
  glow.addColorStop(0.45, "rgba(255,225,180,0)");
  glow.addColorStop(1, "rgba(0,0,0,0.32)");
  context.fillStyle = glow;
  context.fillRect(0, 0, width, height);
  // A rounded edge: a bright rim at the top, a dark one at the bottom and right.
  context.fillStyle = "rgba(255,235,205,0.3)";
  context.fillRect(0, 0, width, 3);
  context.fillStyle = "rgba(0,0,0,0.35)";
  context.fillRect(0, height - 4, width, 4);
  context.fillRect(width - 4, 0, 4, height);
  // A darker crease along the spine.
  context.fillStyle = "rgba(0,0,0,0.28)";
  context.fillRect(18, 0, 3, height);
  context.strokeStyle = css("--stitch");
  context.lineWidth = 1.5;
  context.setLineDash([7, 5]);
  context.strokeRect(30, 14, width - 44, height - 28);
  context.setLineDash([]);
}

// A picture standing a little above the cover, so it throws a shadow.
function raised(context, picture, x, y, size) {
  context.save();
  context.shadowColor = "rgba(0,0,0,0.5)";
  context.shadowBlur = 14;
  context.shadowOffsetX = 5;
  context.shadowOffsetY = 8;
  context.drawImage(picture, x, y, size, size);
  context.restore();
}

function words(context, text, x, y, size, css, maxWidth) {
  context.fillStyle = css("--stitch");
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.font = `600 ${size}px ${css("--brand")}, ${css("--sans")}, sans-serif`;
  context.fillText(text, x, y, maxWidth);
}

export function paintMenu(context, width, height, css) {
  leather(context, width, height, css);
  const middle = width / 2 + 8;
  const size = Math.min(width - 112, height - 260);
  const top = Math.max(48, (height - size - 170) / 2);
  const picture = art[document.documentElement.dataset.theme] ?? art.light;
  raised(context, picture, middle - size / 2, top, size);

  let y = top + size + 36;
  words(context, "Twiggy Genie", middle, y, 28, css, width - 80);
  y += 30;
  context.font = `15px ${css("--sans")}, system-ui, sans-serif`;
  context.fillText("Food for your diet, allergies and budget", middle, y, width - 80);
  y += 30;
  context.strokeStyle = css("--stitch");
  context.lineWidth = 1.5;
  context.beginPath();
  context.roundRect(middle - 80, y, 160, 44, 22);
  context.stroke();
  words(context, "Open the menu", middle, y + 23, 15, css);
}
paintMenu.load = loadArt;

export function paintBill(context, width, height, css) {
  leather(context, width, height, css);
  const middle = width / 2 + 8;
  const size = Math.min(width * 0.45, height - 140);
  const top = Math.max(24, (height - size - 60) / 2);
  const picture = art[document.documentElement.dataset.theme] ?? art.light;
  raised(context, picture, middle - size / 2, top, size);
  words(context, "Your bill", middle, top + size + 34, 28, css);
}
paintBill.load = loadArt;
