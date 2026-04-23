import { Router, type IRouter } from "express";
import healthRouter from "./health";
import sitesRouter from "./sites";
import extraRouter from "./extra";

const router: IRouter = Router();

router.use(healthRouter);
router.use(sitesRouter);
router.use(extraRouter);

export default router;
