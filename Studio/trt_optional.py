"""Optional TensorRT 10 Python backend for the temporal regressor."""


def network(weights, fp16):
    import tensorrt as trt
    import numpy as np

    log = trt.Logger(trt.Logger.ERROR)
    builder = trt.Builder(log)
    net = builder.create_network(0)
    cfg = builder.create_builder_config()
    cfg.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, 64 << 20)
    if fp16 and builder.platform_has_fast_fp16:
        cfg.set_flag(trt.BuilderFlag.FP16)
    prof = builder.create_optimization_profile()
    x = net.add_input("input", trt.float32, (-1, 33))
    prof.set_shape("input", (1, 33), (512, 33), (32768, 33))
    cfg.add_optimization_profile(prof)
    for i, (w, b) in enumerate(zip(weights[:3], weights[3:])):
        m = net.add_constant(w.shape, w).get_output(0)
        bias = net.add_constant((1, b.size), b).get_output(0)
        x = net.add_matrix_multiply(
            x, trt.MatrixOperation.NONE, m, trt.MatrixOperation.NONE
        ).get_output(0)
        x = net.add_elementwise(x, bias, trt.ElementWiseOperation.SUM).get_output(0)
        if i < 2:
            x = net.add_activation(x, trt.ActivationType.TANH).get_output(0)
    x.name = "result"
    net.mark_output(x)
    binary = builder.build_serialized_network(net, cfg)
    runtime = trt.Runtime(log)
    engine = runtime.deserialize_cuda_engine(binary)
    ctx = engine.create_execution_context()

    def run(n, src, dst, keep=(log, runtime, engine)):
        if not (
            ctx.set_input_shape("input", (n, 33))
            and ctx.set_tensor_address("input", src)
            and ctx.set_tensor_address("result", dst)
            and ctx.execute_async_v3(0)
        ):
            raise RuntimeError("TensorRT")

    return run
