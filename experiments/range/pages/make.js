// make("button", { textContent: "Save" }, ...children) is a new element with those properties and children.
const make = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
