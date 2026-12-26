// The drawing for each dish, picked by words in its name. Files are in assets/food/.
import bhel from "../../assets/food/bhel.svg";
import biryani from "../../assets/food/biryani.svg";
import brownie from "../../assets/food/brownie.svg";
import chickenBowl from "../../assets/food/chicken_bowl.svg";
import chickenCurry from "../../assets/food/chicken_curry.svg";
import chikki from "../../assets/food/chikki.svg";
import chilliPaneer from "../../assets/food/chilli_paneer.svg";
import choleBhature from "../../assets/food/chole_bhature.svg";
import crab from "../../assets/food/crab.svg";
import custard from "../../assets/food/custard.svg";
import dal from "../../assets/food/dal.svg";
import dosa from "../../assets/food/dosa.svg";
import eggBiryani from "../../assets/food/egg_biryani.svg";
import eggFriedRice from "../../assets/food/egg_fried_rice.svg";
import fishFry from "../../assets/food/fish_fry.svg";
import friedRice from "../../assets/food/fried_rice.svg";
import gulabJamun from "../../assets/food/gulab_jamun.svg";
import idli from "../../assets/food/idli.svg";
import jeeraRice from "../../assets/food/jeera_rice.svg";
import kathiRoll from "../../assets/food/kathi_roll.svg";
import khichdi from "../../assets/food/khichdi.svg";
import lemonRice from "../../assets/food/lemon_rice.svg";
import manchurian from "../../assets/food/manchurian.svg";
import noodles from "../../assets/food/noodles.svg";
import paneerBiryani from "../../assets/food/paneer_biryani.svg";
import paneerCurry from "../../assets/food/paneer_curry.svg";
import paneerSalad from "../../assets/food/paneer_salad.svg";
import paniPuri from "../../assets/food/pani_puri.svg";
import paratha from "../../assets/food/paratha.svg";
import pavBhaji from "../../assets/food/pav_bhaji.svg";
import prawnCurry from "../../assets/food/prawn_curry.svg";
import rasmalai from "../../assets/food/rasmalai.svg";
import salad from "../../assets/food/salad.svg";
import thali from "../../assets/food/thali.svg";
import upma from "../../assets/food/upma.svg";
import vada from "../../assets/food/vada.svg";
import vadaPav from "../../assets/food/vada_pav.svg";

// Most specific first: "egg fried rice" must win over "fried rice".
const RULES = [
  ["paneer biryani", paneerBiryani],
  ["veg dum biryani", paneerBiryani],
  ["egg biryani", eggBiryani],
  ["biryani", biryani],
  ["egg fried rice", eggFriedRice],
  ["fried rice", friedRice],
  ["lemon rice", lemonRice],
  ["jeera rice", jeeraRice],
  ["dosa", dosa],
  ["idli", idli],
  ["vada pav", vadaPav],
  ["dabeli", vadaPav],
  ["vada", vada],
  ["upma", upma],
  ["chole bhature", choleBhature],
  ["paratha", paratha],
  ["kathi roll", kathiRoll],
  ["pani puri", paniPuri],
  ["bhel", bhel],
  ["chaat", bhel],
  ["pav bhaji", pavBhaji],
  ["noodles", noodles],
  ["manchurian", manchurian],
  ["chilli paneer", chilliPaneer],
  ["paneer tikka salad", paneerSalad],
  ["salad", salad],
  ["paneer", paneerCurry],
  ["dal", dal],
  ["fish", fishFry],
  ["prawn", prawnCurry],
  ["crab", crab],
  ["khichdi", khichdi],
  ["chicken bowl", chickenBowl],
  ["chicken", chickenCurry],
  ["rogan josh", chickenCurry],
  ["thali", thali],
  ["gulab jamun", gulabJamun],
  ["rasmalai", rasmalai],
  ["brownie", brownie],
  ["custard", custard],
  ["chikki", chikki],
];

export function foodArt(name) {
  const lower = name.toLowerCase();
  const found = RULES.find(([word]) => lower.includes(word));
  return found?.[1].src; // no drawing for a dish we do not know
}
