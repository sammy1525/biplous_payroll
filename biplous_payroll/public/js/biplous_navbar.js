(() => {
  const buttonId = "biplous-payroll-quick-access";
  const allowedRoles = new Set(["HR Manager", "System Manager"]);
  let observer;

  const hasAccess = () => {
    if (!window.frappe) {
      return false;
    }

    if (frappe.session?.user === "Administrator") {
      return true;
    }

    return (frappe.user_roles || []).some((role) => allowedRoles.has(role));
  };

  const addButton = () => {
    if (!document.body || !hasAccess()) {
      return;
    }

    if (document.getElementById(buttonId)) {
      observer?.disconnect();
      return;
    }

    const button = document.createElement("a");
    button.id = buttonId;
    button.href = "/desk/biplous-payroll";
    button.title = __("Open Biplous Payroll");
    button.setAttribute("aria-label", __("Open Biplous Payroll"));

    const logo = document.createElement("img");
    logo.src = "/assets/biplous_payroll/images/biplous-b.svg";
    logo.alt = "B";
    button.appendChild(logo);

    document.body.appendChild(button);
    observer?.disconnect();
  };

  observer = new MutationObserver(addButton);
  observer.observe(document.documentElement, {
    childList: true,
    subtree: true,
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", addButton, { once: true });
  } else {
    addButton();
  }
})();
