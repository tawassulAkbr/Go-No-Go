export const timing = { micro: .16, page: .32, stagger: .055 }
export const pageMotion = { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -8 }, transition: { duration: timing.page } }
export const listMotion = { hidden: { opacity: 1 }, show: { opacity: 1, transition: { staggerChildren: timing.stagger } } }
export const itemMotion = { hidden: { opacity: 0, y: 12 }, show: { opacity: 1, y: 0, transition: { duration: .3 } } }
