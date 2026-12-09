import subprocess

import pytest

from labgrid.exceptions import InvalidConfigError
from labgrid.resource.udev import IMXUSBLoader, MXSUSBLoader, RKUSBLoader
from labgrid.resource.remote import NetworkRKUSBLoader
from labgrid.driver.usbloader import CommandBootstrapDriver


class FakeDevice:
    """Fake USB device to use for testing"""
    subsystem = 'usb'
    device_type = 'usb_device'
    properties= {'BUSNUM': 1, 'DEVNUM': 2}
    sys_name = '3/4'


class FakeLoaderDevice(FakeDevice):
    """Fake USB loader device that also carries its USB IDs"""
    properties = {'BUSNUM': 1, 'DEVNUM': 2, 'ID_VENDOR_ID': '2207', 'ID_MODEL_ID': '350a'}


def _command_bootstrap(target, **kwargs):
    r = RKUSBLoader(target, name=None)
    r.avail = True
    r.device = FakeLoaderDevice()
    d = CommandBootstrapDriver(target, name=None, **kwargs)
    target.activate(d)
    return r, d


@pytest.mark.parametrize('loader_cls', [
    IMXUSBLoader, MXSUSBLoader, RKUSBLoader,
])
def test_commandbootstrap_binds_any_loader(target, loader_cls):
    r = loader_cls(target, name=None)
    d = CommandBootstrapDriver(target, cmd=['tool', '{image}'], name=None)
    assert d.loader is r


def test_commandbootstrap_network_create(target):
    r = NetworkRKUSBLoader(target, busnum=1, devnum=2, path='a/path',
                           vendor_id=1234, model_id=5678, name=None,
                           host='localhost')
    d = CommandBootstrapDriver(target, cmd=['rk-usb-loader', '{image}'], name=None)
    assert d.loader is r


def test_commandbootstrap_load(target, mocker, tmpdir):
    r, d = _command_bootstrap(
        target,
        cmd=['rk-usb-loader', '-p', '{path}', '--bus={busnum:03d}', '--dev={devnum}',
             '--id={vendor_id:04x}:{model_id:04x}', '{image}', '{{literal}}'],
    )
    image = tmpdir.join('barebox.img').strpath
    with open(image, 'wb') as outf:
        outf.write(b'barebox')

    pwrap = mocker.patch('labgrid.driver.usbloader.processwrapper')
    d.load(image)
    pwrap.check_output.assert_called_once_with(
        ['rk-usb-loader', '-p', '3/4', '--bus=001', '--dev=2', '--id=2207:350a', image, '{literal}'],
        print_on_silent_log=True,
    )


def test_commandbootstrap_image_and_tool_from_env(target, mocker, tmpdir):
    image = tmpdir.join('barebox.img').strpath
    with open(image, 'wb') as outf:
        outf.write(b'barebox')
    target.env = mocker.MagicMock()
    target.env.config.get_tool.return_value = '/opt/barebox/rk-usb-loader'
    target.env.config.get_image_path.return_value = image

    r, d = _command_bootstrap(target, cmd=['rk-usb-loader', '{image}'], image='bootloader')
    target.env.config.get_tool.assert_called_once_with('rk-usb-loader')

    pwrap = mocker.patch('labgrid.driver.usbloader.processwrapper')
    d.load()
    target.env.config.get_image_path.assert_called_once_with('bootloader')
    pwrap.check_output.assert_called_once_with(
        ['/opt/barebox/rk-usb-loader', image], print_on_silent_log=True)


def test_commandbootstrap_no_image(target):
    _, d = _command_bootstrap(target, cmd=['rk-usb-loader', '{image}'])
    with pytest.raises(ValueError, match='no image'):
        d.load()


def test_commandbootstrap_retry(target, mocker, tmpdir):
    image = tmpdir.join('barebox.img').strpath
    with open(image, 'wb') as outf:
        outf.write(b'barebox')
    error = subprocess.CalledProcessError(1, 'rk-usb-loader')

    _, d = _command_bootstrap(target, cmd=['rk-usb-loader', '{image}'], retry_timeout=10)
    pwrap = mocker.patch('labgrid.driver.usbloader.processwrapper')
    pwrap.check_output.side_effect = [error, None]
    d.load(image)
    assert pwrap.check_output.call_count == 2


def test_commandbootstrap_no_retry_by_default(target, mocker, tmpdir):
    image = tmpdir.join('barebox.img').strpath
    with open(image, 'wb') as outf:
        outf.write(b'barebox')
    error = subprocess.CalledProcessError(1, 'rk-usb-loader')

    _, d = _command_bootstrap(target, cmd=['rk-usb-loader', '{image}'])
    pwrap = mocker.patch('labgrid.driver.usbloader.processwrapper')
    pwrap.check_output.side_effect = error
    with pytest.raises(subprocess.CalledProcessError):
        d.load(image)
    assert pwrap.check_output.call_count == 1


@pytest.mark.parametrize('cmd, match', [
    ([], 'must not be empty'),
    (['tool', '{pth}'], r'unknown placeholder \{pth\}'),
    (['tool', '{image.__class__}'], 'unknown placeholder'),
    (['tool', '{}'], 'unknown placeholder'),
    (['tool', '{image'], 'invalid'),
    (['{path}/tool', '{image}'], 'must not contain placeholders'),
])
def test_commandbootstrap_invalid_cmd(target, cmd, match):
    RKUSBLoader(target, name=None)
    with pytest.raises(InvalidConfigError, match=match):
        CommandBootstrapDriver(target, cmd=cmd, name=None)


def test_commandbootstrap_cmd_must_be_list(target):
    RKUSBLoader(target, name=None)
    with pytest.raises(TypeError):
        CommandBootstrapDriver(target, cmd='rk-usb-loader {image}', name=None)
