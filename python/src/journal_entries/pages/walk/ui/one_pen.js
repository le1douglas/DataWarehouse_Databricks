// only on a secure page: http://localhost, or https
// the handlers are named functions, which the browser never adds twice to the same target

const ONE_PEN_SERVICE = "983dd3da-d46f-bc05-0100-00c278b6b50a";
const onePenCharacteristic = (number) => `983dd3da-d46f-bc05-0100-${String(number).padStart(2, "0")}c278b6b50a`;
// never 05: a subscribe makes the pen send the readings saved by its button, and delete them
const ONE_PEN_LIVE = [1, 2, 3];
// not needed for the live values, so a failure is ignored
const ONE_PEN_OTHERS = [4, 6];

let onePen = null;
let onePenCharacteristics = [];
let onePenConnecting = false;

async function connectOnePen() {
  if (onePenConnecting) return;
  onePenConnecting = true;
  emitEvent("one_pen_connecting", { connecting: true });
  try {
    if (!navigator.bluetooth) throw new Error("this browser has no Web Bluetooth: use Chrome on http://localhost");
    const device = await navigator.bluetooth.requestDevice({ filters: [{ services: [ONE_PEN_SERVICE] }] });
    dropOnePenStream();
    onePen = device;
    onePen.addEventListener("gattserverdisconnected", handleOnePenDisconnected);
    const service = await (await onePen.gatt.connect()).getPrimaryService(ONE_PEN_SERVICE);
    for (const number of ONE_PEN_LIVE) await subscribeOnePen(service, number);
    for (const number of ONE_PEN_OTHERS) await subscribeOnePen(service, number).catch(console.warn);
    emitEvent("one_pen_connected", { name: onePen.name || "" });
  } catch (error) {
    // NotFoundError: the chooser was closed without a pen, nothing started
    if (error.name !== "NotFoundError") {
      // quietly: the error tells Python the connection is gone
      dropOnePenStream();
      emitEvent("one_pen_error", { message: String(error.message || error) });
    }
  } finally {
    onePenConnecting = false;
    emitEvent("one_pen_connecting", { connecting: false });
  }
}

function dropOnePenStream() {
  for (const characteristic of onePenCharacteristics) {
    characteristic.removeEventListener("characteristicvaluechanged", handleOnePenNotify);
    characteristic.stopNotifications().catch(() => {});
  }
  onePenCharacteristics = [];
  if (onePen) {
    onePen.removeEventListener("gattserverdisconnected", handleOnePenDisconnected);
    if (onePen.gatt.connected) onePen.gatt.disconnect();
  }
}

async function subscribeOnePen(service, number) {
  const characteristic = await service.getCharacteristic(onePenCharacteristic(number));
  characteristic.addEventListener("characteristicvaluechanged", handleOnePenNotify);
  onePenCharacteristics.push(characteristic);
  await characteristic.startNotifications();
}

function handleOnePenNotify(event) {
  const bytes = new Uint8Array(event.target.value.buffer);
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  emitEvent("one_pen_notify", { uuid: event.target.uuid, hex });
}

function handleOnePenDisconnected() {
  emitEvent("one_pen_disconnected");
}
