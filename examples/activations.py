"""Ten activation functions. Every public function in this file becomes one kernel of the unit."""
import math
import jax.numpy as jnp

_SELU_L, _SELU_A = 1.0507009873554805, 1.6732632423543772
_CELU_A = 2.0
_GELU_C = 2.0 * math.sqrt(2.0 / math.pi)


def relu6(x): return jnp.minimum(jnp.maximum(x, 0.0), 6.0)
def hard_sigmoid(x): return jnp.minimum(jnp.maximum(x + 3.0, 0.0), 6.0) * (1.0 / 6.0)
def hard_swish(x): return x * (jnp.minimum(jnp.maximum(x + 3.0, 0.0), 6.0) * (1.0 / 6.0))
def sigmoid(x): return 1.0 / (1.0 + jnp.exp(-x))
def silu(x): return x / (1.0 + jnp.exp(-x))
def gated_silu(y, z): return y * (z / (1.0 + jnp.exp(-z)))
def gelu(x): return x / (1.0 + jnp.exp(-_GELU_C * (x + 0.044715 * x * x * x)))
def elu(x): return jnp.where(x > 0.0, x, jnp.exp(x) - 1.0)
def selu(x): return _SELU_L * jnp.where(x > 0.0, x, _SELU_A * (jnp.exp(x) - 1.0))
def celu(x): return jnp.where(x > 0.0, x, _CELU_A * (jnp.exp(x * (1.0 / _CELU_A)) - 1.0))
