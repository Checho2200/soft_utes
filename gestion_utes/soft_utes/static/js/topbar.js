document.addEventListener('DOMContentLoaded', () => {
  const topbarToggler = document.getElementById('topbarToggler');
  const topbarMenu = document.getElementById('topbarMenu');
  const userDropdown = document.getElementById('userDropdown');
  const dropdownMenu = document.querySelector('.dropdown-menu');

  if (topbarToggler && topbarMenu) {
    topbarToggler.addEventListener('click', () => {
      topbarMenu.classList.toggle('active');
    });

    // Cerrar el menú al hacer clic fuera
    document.addEventListener('click', (e) => {
      const clickFuera = !topbarMenu.contains(e.target) && !topbarToggler.contains(e.target);
      if (clickFuera) {
        topbarMenu.classList.remove('active');
      }
    });
  }

  if (userDropdown && dropdownMenu) {
    userDropdown.addEventListener('click', (e) => {
      e.stopPropagation();
      dropdownMenu.classList.toggle('show');
    });

    document.addEventListener('click', (e) => {
      if (!dropdownMenu.contains(e.target) && !userDropdown.contains(e.target)) {
        dropdownMenu.classList.remove('show');
      }
    });
  }
});
