// SIDEBAR MODERNO - JS
const SidebarConfig = {
	selectors: {
		sidebar: '#sidebar',
		collapseToggle: '[data-sidebar-collapse-toggle]',
		mobileToggle: '[data-sidebar-mobile-toggle]',
		overlay: '[data-sidebar-overlay]',
		menuItem: '.menu-item',
		menuLink: '.menu-link',
		submenu: '.submenu',
		submenuToggle: '[data-submenu-toggle]',
		submenuLink: '.submenu-link',
		menuLeaf: '.menu-link:not([data-submenu-toggle]), .submenu-link'
	},
	classes: {
		collapsed: 'collapsed',
		open: 'open',
		active: 'active',
		mobileOpen: 'mobile-open'
	},
	breakpoints: {
		mobile: 768
	},
	storageKeys: {
		collapsed: 'sidebar-collapsed'
	}
};

const getSidebar = () => document.querySelector(SidebarConfig.selectors.sidebar);
const getCollapseToggle = () => document.querySelector(SidebarConfig.selectors.collapseToggle);
const getMobileToggle = () => document.querySelector(SidebarConfig.selectors.mobileToggle);
const getOverlay = () => document.querySelector(SidebarConfig.selectors.overlay);
const isMobileView = () => window.innerWidth <= SidebarConfig.breakpoints.mobile;

function isDesktopCollapsed() {
	const sidebar = getSidebar();
	return Boolean(sidebar && !isMobileView() && sidebar.classList.contains(SidebarConfig.classes.collapsed));
}

function updateCollapseIcon(collapsed) {
	const sidebar = getSidebar();
	if (!sidebar) {
		return;
	}

	const icon = sidebar.querySelector(`${SidebarConfig.selectors.collapseToggle} i`);
	if (icon) {
		icon.className = collapsed ? 'fas fa-angle-right' : 'fas fa-angle-left';
	}
}

function updateCollapseToggleLabel(collapsed) {
	const toggle = getCollapseToggle();
	if (!toggle) {
		return;
	}

	toggle.setAttribute('aria-label', collapsed ? 'Expandir menú lateral' : 'Colapsar menú lateral');
}

function persistCollapsedState(collapsed) {
	if (isMobileView()) {
		return;
	}

	try {
		localStorage.setItem(SidebarConfig.storageKeys.collapsed, String(collapsed));
	} catch (error) {
		// Ignoramos errores de almacenamiento (por ejemplo, modo incógnito restringido)
	}
}

function applyStoredCollapsedState() {
	const sidebar = getSidebar();
	if (!sidebar) {
		return;
	}

	if (isMobileView()) {
		sidebar.classList.remove(SidebarConfig.classes.collapsed);
		updateCollapseIcon(false);
		updateCollapseToggleLabel(false);
		return;
	}

	// Por defecto, el sidebar inicia expandido
	let shouldCollapse = false;

	try {
		const stored = localStorage.getItem(SidebarConfig.storageKeys.collapsed);
		shouldCollapse = stored === 'true';
	} catch (error) {
		shouldCollapse = false;
	}

	if (shouldCollapse) {
		sidebar.classList.add(SidebarConfig.classes.collapsed);
	} else {
		sidebar.classList.remove(SidebarConfig.classes.collapsed);
	}

	updateCollapseIcon(shouldCollapse);
	updateCollapseToggleLabel(shouldCollapse);

	if (!shouldCollapse) {
		window.requestAnimationFrame(syncOpenSubmenuHeights);
	}
}

function toggleSidebar() {
	const sidebar = getSidebar();
	if (!sidebar) {
		return;
	}

	if (isMobileView()) {
		closeMobileSidebar();
		return;
	}

	const willCollapse = !sidebar.classList.contains(SidebarConfig.classes.collapsed);
	sidebar.classList.toggle(SidebarConfig.classes.collapsed, willCollapse);
	updateCollapseIcon(willCollapse);
	updateCollapseToggleLabel(willCollapse);
	persistCollapsedState(willCollapse);

	if (!willCollapse) {
		window.requestAnimationFrame(syncOpenSubmenuHeights);
	}
}

function closeOtherSubmenus(currentItem) {
	const openItems = document.querySelectorAll(
		`${SidebarConfig.selectors.menuItem}.${SidebarConfig.classes.open}`
	);

	openItems.forEach((item) => {
		if (item === currentItem) {
			return;
		}

		const submenu = item.querySelector(SidebarConfig.selectors.submenu);
		const toggle = item.querySelector(SidebarConfig.selectors.submenuToggle);

		item.classList.remove(SidebarConfig.classes.open);

		if (submenu) {
			submenu.style.maxHeight = '0px';
			submenu.setAttribute('aria-hidden', 'true');
		}

		if (toggle) {
			toggle.setAttribute('aria-expanded', 'false');
			toggle.classList.remove(SidebarConfig.classes.active);
		}
	});
}

function setSubmenuHeight(submenu, isOpen) {
	if (!submenu) {
		return;
	}

	if (isOpen) {
		submenu.style.maxHeight = `${submenu.scrollHeight}px`;
	} else {
		submenu.style.maxHeight = '0px';
	}
}

function toggleSubmenu(toggle) {
	if (!toggle) {
		return;
	}

	const menuItem = toggle.closest(SidebarConfig.selectors.menuItem);
	const submenu = menuItem ? menuItem.querySelector(SidebarConfig.selectors.submenu) : null;

	if (!menuItem || !submenu) {
		return;
	}

	const willOpen = !menuItem.classList.contains(SidebarConfig.classes.open);

	closeOtherSubmenus(menuItem);
	menuItem.classList.toggle(SidebarConfig.classes.open, willOpen);
	toggle.classList.toggle(SidebarConfig.classes.active, willOpen);
	toggle.setAttribute('aria-expanded', String(willOpen));
	submenu.setAttribute('aria-hidden', String(!willOpen));
	setSubmenuHeight(submenu, willOpen);
}

function toggleMobileSidebar() {
	const sidebar = getSidebar();
	const overlay = getOverlay();
	const mobileToggle = getMobileToggle();

	if (!sidebar || !overlay) {
		return;
	}

	const willOpen = !sidebar.classList.contains(SidebarConfig.classes.mobileOpen);

	sidebar.classList.toggle(SidebarConfig.classes.mobileOpen, willOpen);
	overlay.classList.toggle('active', willOpen);
	document.body.classList.toggle('no-scroll', willOpen);

	if (mobileToggle) {
		mobileToggle.setAttribute('aria-expanded', String(willOpen));
	}
}

function closeMobileSidebar() {
	const sidebar = getSidebar();
	const overlay = getOverlay();
	const mobileToggle = getMobileToggle();

	if (!sidebar || !overlay) {
		return;
	}

	sidebar.classList.remove(SidebarConfig.classes.mobileOpen);
	overlay.classList.remove('active');
	document.body.classList.remove('no-scroll');

	if (mobileToggle) {
		mobileToggle.setAttribute('aria-expanded', 'false');
	}
}

function normalizePathname(pathname) {
	if (!pathname) {
		return '';
	}

	return pathname !== '/' ? pathname.replace(/\/$/, '') : '';
}

function setActiveNavigationItem() {
	const currentPath = normalizePathname(window.location.pathname);
	const links = document.querySelectorAll(
		`${SidebarConfig.selectors.menuLink}, ${SidebarConfig.selectors.submenuLink}`
	);

	links.forEach((link) => link.classList.remove(SidebarConfig.classes.active));

	links.forEach((link) => {
		const href = link.getAttribute('href');
		if (!href || href === '#') {
			return;
		}

		let linkPath = '';

		try {
			linkPath = normalizePathname(new URL(href, window.location.origin).pathname);
		} catch (error) {
			return;
		}

		if (linkPath !== currentPath) {
			return;
		}

		link.classList.add(SidebarConfig.classes.active);

		if (!link.classList.contains('submenu-link')) {
			return;
		}

		const parentItem = link.closest(SidebarConfig.selectors.menuItem);
		const toggle = parentItem
			? parentItem.querySelector(SidebarConfig.selectors.submenuToggle)
			: null;

		if (!parentItem || !toggle) {
			return;
		}

		parentItem.classList.add(SidebarConfig.classes.open);
		toggle.classList.add(SidebarConfig.classes.active);
		toggle.setAttribute('aria-expanded', 'true');

		const submenu = parentItem.querySelector(SidebarConfig.selectors.submenu);
		if (submenu) {
			submenu.setAttribute('aria-hidden', 'false');
			setSubmenuHeight(submenu, true);
		}
	});
}

function handleWindowResize() {
	if (!isMobileView()) {
		closeMobileSidebar();
		applyStoredCollapsedState();
	} else {
		const sidebar = getSidebar();
		if (sidebar) {
			sidebar.classList.remove(SidebarConfig.classes.collapsed);
			updateCollapseIcon(false);
			updateCollapseToggleLabel(false);
		}
	}

	window.requestAnimationFrame(syncOpenSubmenuHeights);
}

function handleKeyShortcuts(event) {
	if (event.altKey && event.key.toLowerCase() === 's') {
		event.preventDefault();
		toggleSidebar();
		return;
	}

	if (event.key === 'Escape') {
		closeMobileSidebar();
	}
}

function handleSubmenuToggleClick(event) {
	event.preventDefault();
	toggleSubmenu(event.currentTarget);
}

function handleSubmenuToggleKeydown(event) {
	if (event.key !== 'Enter' && event.key !== ' ') {
		return;
	}

	event.preventDefault();
	toggleSubmenu(event.currentTarget);
}

function handleMenuLeafClick() {
	if (isMobileView()) {
		closeMobileSidebar();
	}
}

function syncOpenSubmenuHeights() {
	const openSubmenus = document.querySelectorAll(
		`${SidebarConfig.selectors.menuItem}.${SidebarConfig.classes.open} ${SidebarConfig.selectors.submenu}`
	);

	openSubmenus.forEach((submenu) => setSubmenuHeight(submenu, true));
}

function initializeSubmenuToggles() {
	const toggles = document.querySelectorAll(SidebarConfig.selectors.submenuToggle);

	toggles.forEach((toggle) => {
		toggle.addEventListener('click', handleSubmenuToggleClick);
		toggle.addEventListener('keydown', handleSubmenuToggleKeydown);
	});
}

function initializeMenuLeafListeners() {
	const links = document.querySelectorAll(SidebarConfig.selectors.menuLeaf);

	links.forEach((link) => {
		link.addEventListener('click', handleMenuLeafClick);
	});
}

function initializeToggleButtons() {
	const collapseToggle = getCollapseToggle();
	const mobileToggle = getMobileToggle();
	const overlay = getOverlay();

	if (collapseToggle) {
		collapseToggle.addEventListener('click', toggleSidebar);
	}

	if (mobileToggle) {
		mobileToggle.addEventListener('click', toggleMobileSidebar);
	}

	if (overlay) {
		overlay.addEventListener('click', closeMobileSidebar);
	}
}

function initializeHoverPeek() {
	const sidebar = getSidebar();
	if (!sidebar) {
		return;
	}

	sidebar.addEventListener('mouseenter', handleSidebarPointerEnter);
	sidebar.addEventListener('mouseleave', handleSidebarPointerLeave);
	sidebar.addEventListener('focusin', handleSidebarFocusIn);
	sidebar.addEventListener('focusout', handleSidebarFocusOut);
}

function initializeSidebarEvents() {
	window.addEventListener('resize', handleWindowResize);
	document.addEventListener('keydown', handleKeyShortcuts);
}

function initializeSidebar() {
	const sidebar = getSidebar();
	if (!sidebar) {
		return;
	}

	applyStoredCollapsedState();
	setActiveNavigationItem();
	initializeSubmenuToggles();
	initializeMenuLeafListeners();
	initializeToggleButtons();
	initializeSidebarEvents();
	syncOpenSubmenuHeights();
}

document.addEventListener('DOMContentLoaded', initializeSidebar);

// Expose functions globally for legacy inline handlers (if any template still references them)
window.toggleSidebar = toggleSidebar;
window.toggleSubmenu = toggleSubmenu;
window.toggleMobileSidebar = toggleMobileSidebar;
window.closeMobileSidebar = closeMobileSidebar;