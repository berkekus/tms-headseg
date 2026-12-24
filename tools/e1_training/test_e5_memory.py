"""CPU convolution equivalence and scratch-space checks for the E5 worker."""

import unittest
from unittest.mock import patch

import demo

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "Requires the inference runtime with torch")
class E5MemoryTests(unittest.TestCase):
    def test_slab_edges_and_workspace(self):
        generator = torch.Generator().manual_seed(37)
        with torch.inference_mode():
            for depth, step, bias in [(7, 1, False), (9, 4, True), (8, 4, False), (5, 8, True)]:
                with self.subTest(depth=depth, step=step, bias=bias):
                    conv = torch.nn.Conv3d(4, 3, 3, padding=1, bias=bias)
                    # A non-contiguous input also exercises real neighbours at slab edges.
                    x = torch.randn(2, 4, depth, 7, 12, generator=generator)[..., ::2]
                    plane = x[:, :, 0].numel() * 27 * x.element_size()
                    expected = conv(x)
                    with patch("torch.nn.functional.conv3d", wraps=torch.nn.functional.conv3d) as call:
                        result = demo._e5_conv3d(conv, x, workspace_bytes=step * plane)
                    torch.testing.assert_close(result, expected)
                    self.assertEqual(call.call_count, (depth + step - 1) // step)
                    for invocation in call.call_args_list:
                        # At most two extra input planes supply the boundary context.
                        self.assertLessEqual(invocation.args[0].shape[2], step + 2)

    def test_dispatch_keeps_weights_and_skips_unsupported_layers(self):
        net = torch.nn.Sequential(
            torch.nn.Conv3d(2, 4, 3, padding=1),
            torch.nn.Conv3d(4, 4, 3, padding=1, stride=2),
            torch.nn.Conv3d(4, 4, 1),
            torch.nn.Conv3d(4, 4, 3, padding=1, groups=2),
            torch.nn.Conv3d(4, 4, 3, padding=1, padding_mode="reflect"),
        )
        before = {key: value.clone() for key, value in net.state_dict().items()}
        with patch("torch.backends.mkldnn.is_available", return_value=True):
            demo._limit_e5_cpu_workspace(net)
        self.assertIs(net[0].forward.__func__, torch.nn.Conv3d.forward)
        with patch("torch.backends.mkldnn.is_available", return_value=False):
            demo._limit_e5_cpu_workspace(net)
        self.assertIs(net[0].forward.__func__, demo._e5_conv3d)
        for layer in list(net)[1:]:
            self.assertIs(layer.forward.__func__, torch.nn.Conv3d.forward)
        net.load_state_dict(before, strict=True)
        torch.testing.assert_close(net.state_dict(), before, rtol=0, atol=0)

    def test_grad_enabled_uses_original_convolution(self):
        layer = torch.nn.Conv3d(2, 3, 3, padding=1)
        x = torch.randn(1, 2, 5, 6, 7, requires_grad=True)
        with patch("torch.nn.functional.conv3d", wraps=torch.nn.functional.conv3d) as call:
            demo._e5_conv3d(layer, x, workspace_bytes=1).sum().backward()
        self.assertEqual(call.call_count, 1)
        self.assertIsNotNone(x.grad)
