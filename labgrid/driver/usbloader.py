import string
import subprocess
import warnings
import attr

from ..exceptions import InvalidConfigError
from ..factory import target_factory
from ..protocol import BootstrapProtocol
from ..step import step
from .common import Driver
from ..util.managedfile import ManagedFile
from ..util.timeout import Timeout
from ..util.helper import processwrapper


@target_factory.reg_driver
@attr.s(eq=False)
class MXSUSBDriver(Driver, BootstrapProtocol):
    bindings = {
        "loader": {"MXSUSBLoader", "NetworkMXSUSBLoader"},
    }

    image = attr.ib(default=None)

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self.tool = self.target.get_tool('mxs-usb-loader')

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename=None):
        if filename is None and self.image is not None:
            filename = self.target.env.config.get_image_path(self.image)
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        processwrapper.check_output(
            self.loader.command_prefix + [self.tool, "0", mf.get_remote_path()],
            print_on_silent_log=True
        )


@target_factory.reg_driver
@attr.s(eq=False)
class IMXUSBDriver(Driver, BootstrapProtocol):
    bindings = {
        "loader": {"IMXUSBLoader", "NetworkIMXUSBLoader", "MXSUSBLoader", "NetworkMXSUSBLoader"},
    }

    image = attr.ib(default=None)
    verify = attr.ib(default=True, validator=attr.validators.instance_of(bool))

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self.tool = self.target.get_tool('imx-usb-loader')

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename=None):
        if filename is None and self.image is not None:
            filename = self.target.env.config.get_image_path(self.image)
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        command = [self.tool, "-p", str(self.loader.path)]
        if self.verify:
            command.append("-c")
        command.append(mf.get_remote_path())

        processwrapper.check_output(
            self.loader.command_prefix + command,
            print_on_silent_log=True
        )


@target_factory.reg_driver
@attr.s(eq=False)
class RKUSBDriver(Driver, BootstrapProtocol):
    bindings = {
        "loader": {"RKUSBLoader", "NetworkRKUSBLoader"},
    }

    image = attr.ib(default=None)
    usb_loader = attr.ib(default=None)

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        tools = {}
        if self.target.env:
            tools = self.target.env.config.data.get('tools') or {}
        if 'rkdeveloptool' not in tools and 'rk-usb-loader' in tools:
            # Backward compatibility: the rkdeveloptool binary used to be
            # configured under the (misnamed) 'rk-usb-loader' tools key, which
            # is now used by the RKBootstrapDriver instead.
            warnings.warn(
                "Configuring rkdeveloptool under the 'rk-usb-loader' tools key is "
                "deprecated, use the 'rkdeveloptool' key instead",
                DeprecationWarning,
            )
            self.tool = self.target.get_tool('rk-usb-loader')
        else:
            self.tool = self.target.get_tool('rkdeveloptool')

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename=None):
        if self.target.env:
            usb_loader = self.target.env.config.get_image_path(self.usb_loader)
            mf = ManagedFile(usb_loader, self.loader)
            mf.sync_to_resource()

        timeout = Timeout(3.0)
        while True:
            try:
                processwrapper.check_output(
                    self.loader.command_prefix +
                    [self.tool, 'db', mf.get_remote_path()],
                    print_on_silent_log=True
                )
                break
            except subprocess.CalledProcessError:
                if timeout.expired:
                    raise

        if filename is None and self.image is not None:
            filename = self.target.env.config.get_image_path(self.image)
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        timeout = Timeout(3.0)
        while True:
            try:
                processwrapper.check_output(
                    self.loader.command_prefix +
                    [self.tool, 'wl', '0x40', mf.get_remote_path()],
                    print_on_silent_log=True
                )
                break
            except subprocess.CalledProcessError:
                if timeout.expired:
                    raise


@target_factory.reg_driver
@attr.s(eq=False)
class RKBootstrapDriver(Driver, BootstrapProtocol):
    """The RKBootstrapDriver uploads a combined barebox image into a Rockchip
    SoC in MaskROM mode using barebox's ``rk-usb-loader`` tool.

    In contrast to the :any:`RKUSBDriver` (which uses rkdeveloptool's ``db`` and
    ``wl`` commands to flash a bootloader to storage), this driver loads the
    image into RAM and executes it, i.e. it performs a true bootstrap.
    """
    bindings = {
        "loader": {"RKUSBLoader", "NetworkRKUSBLoader"},
    }

    image = attr.ib(default=None)

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self.tool = self.target.get_tool('rk-usb-loader')

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename=None):
        if filename is None and self.image is not None:
            filename = self.target.env.config.get_image_path(self.image)
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        timeout = Timeout(3.0)
        while True:
            try:
                processwrapper.check_output(
                    self.loader.command_prefix +
                    [self.tool, mf.get_remote_path()],
                    print_on_silent_log=True
                )
                break
            except subprocess.CalledProcessError:
                if timeout.expired:
                    raise


@target_factory.reg_driver
@attr.s(eq=False)
class UUUDriver(Driver, BootstrapProtocol):
    bindings = {
        "loader": {"IMXUSBLoader", "NetworkIMXUSBLoader", "MXSUSBLoader", "NetworkMXSUSBLoader"},
    }

    image = attr.ib(default=None)
    script = attr.ib(default='', validator=attr.validators.instance_of(str))

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self.tool = self.target.get_tool('uuu-loader')

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename=None):
        if filename is None and self.image is not None:
            filename = self.target.env.config.get_image_path(self.image)
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        cmd = ['-b', self.script] if self.script else []

        processwrapper.check_output(
            self.loader.command_prefix + [self.tool] + cmd + [mf.get_remote_path()],
            print_on_silent_log=True
        )


@target_factory.reg_driver
@attr.s(eq=False)
class BDIMXUSBDriver(Driver, BootstrapProtocol):
    """
    This is a Driver for the Boundary Devices imx_usb_loader available from
    https://github.com/boundarydevices/imx_usb_loader

    It supports loading the second stage bootloader to a SDP gadget implemented
    by the first stage bootloader in SRAM. Accordingly, the image to upload
    must be specified explicitly.
    """
    bindings = {
        "loader": {"IMXUSBLoader", "NetworkIMXUSBLoader"},
    }

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self.tool = self.target.get_tool('imx_usb')

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename):
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        processwrapper.check_output(
            self.loader.command_prefix + [
                self.tool,
                f"--bus={self.loader.busnum}",
                f"--device={self.loader.devnum}",
                mf.get_remote_path(),
            ],
            print_on_silent_log=True
        )


@target_factory.reg_driver
@attr.s(eq=False)
class CommandBootstrapDriver(Driver, BootstrapProtocol):
    """Bootstrap a device by running a configurable command.

    The loader drivers above differ mostly in the command they run. This
    driver takes the command from the configuration instead, so any tool that
    uploads an image to a USB loader can be used without a dedicated driver.

    The elements of ``cmd`` are Python format strings. ``{image}`` is replaced
    by the path of the image on the host that has the loader attached,
    ``{path}``, ``{busnum}``, ``{devnum}``, ``{vendor_id}`` and ``{model_id}``
    by the properties of the bound loader resource. The first element names
    the tool; it is looked up in the ``tools`` section of the environment and
    takes no placeholders.
    """
    bindings = {
        "loader": {
            "IMXUSBLoader", "NetworkIMXUSBLoader",
            "MXSUSBLoader", "NetworkMXSUSBLoader",
            "RKUSBLoader", "NetworkRKUSBLoader",
        },
    }

    PLACEHOLDERS = ("image", "path", "busnum", "devnum", "vendor_id", "model_id")

    cmd = attr.ib(validator=attr.validators.deep_iterable(
        member_validator=attr.validators.instance_of(str),
        iterable_validator=attr.validators.instance_of(list),
    ))
    image = attr.ib(default=None)
    retry_timeout = attr.ib(default=0.0, converter=float, validator=attr.validators.ge(0.0))

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        if not self.cmd:
            raise InvalidConfigError("CommandBootstrapDriver: 'cmd' must not be empty")
        if self._fields(self.cmd[0]):
            raise InvalidConfigError(
                f"CommandBootstrapDriver: the tool {self.cmd[0]!r} must not contain placeholders"
            )
        for arg in self.cmd[1:]:
            for field in self._fields(arg):
                if field not in self.PLACEHOLDERS:
                    raise InvalidConfigError(
                        f"CommandBootstrapDriver: unknown placeholder {{{field}}} in 'cmd' argument {arg!r}, "
                        f"supported are: {', '.join('{' + p + '}' for p in self.PLACEHOLDERS)}"
                    )
        self.tool = self.cmd[0]
        if self.target.env:
            self.tool = self.target.env.config.get_tool(self.tool)

    @staticmethod
    def _fields(arg):
        """The placeholder names in a 'cmd' argument, checked when the
        configuration is loaded rather than at the first bootstrap."""
        try:
            return [field for _, field, _, _ in string.Formatter().parse(arg) if field is not None]
        except ValueError as e:
            raise InvalidConfigError(f"CommandBootstrapDriver: invalid 'cmd' argument {arg!r}: {e}") from e

    def on_activate(self):
        pass

    def on_deactivate(self):
        pass

    @Driver.check_active
    @step(args=['filename'])
    def load(self, filename=None):
        if filename is None and self.image is not None:
            filename = self.target.env.config.get_image_path(self.image)
        if filename is None:
            raise ValueError("CommandBootstrapDriver: no image given and no 'image' configured")
        mf = ManagedFile(filename, self.loader)
        mf.sync_to_resource()

        values = {
            "image": mf.get_remote_path(),
            "path": self.loader.path,
            "busnum": self.loader.busnum,
            "devnum": self.loader.devnum,
            "vendor_id": self.loader.vendor_id,
            "model_id": self.loader.model_id,
        }
        command = [self.tool] + [arg.format(**values) for arg in self.cmd[1:]]

        # Some ROM loaders enumerate before they accept transfers.
        timeout = Timeout(self.retry_timeout)
        while True:
            try:
                processwrapper.check_output(
                    self.loader.command_prefix + command,
                    print_on_silent_log=True
                )
                break
            except subprocess.CalledProcessError:
                if timeout.expired:
                    raise
