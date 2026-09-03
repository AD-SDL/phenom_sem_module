"""REST-based node for the Thermo Fischer Phenom SEM"""

from typing import Annotated, ClassVar, Optional
from pathlib import Path
import time
from datetime import datetime
import traceback

from madsci.common.types.admin_command_types import AdminCommandResponse
from madsci.common.types.node_types import (
    NodeIntrinsicLocationDefinition,
    NodeRepresentationTemplateDefinition,
    RestNodeConfig,
)
from madsci.common.types.resource_types import (
    DiscreteConsumable,
    Slot,
)
from madsci.node_module.helpers import action
from madsci.node_module.rest_node_module import RestNode

# Phenom imports 
import PyPhenom as ppi


class PhenomNodeConfig(RestNodeConfig):
    """Configuration for the Phenom node."""

    # TODO: Test pulling these from an env

    phenom_ip_address: Optional[str] = 'Simulator'
    """IP Address of the Phenom SEM"""
    phenom_id: Optional[str] = 'Simulator'  
    """PhenomID of the Phenom SEM"""
    phenom_username: Optional[str] = ''
    """Vendor provided username for the Phenom SEM"""
    phenom_password: Optional[str] = ''
    """Vendor provided password for the Phenom SEM"""
    state_update_interval: Optional[float] = 5.0
    """Interval for updating module state in seconds."""


class PhenomNode(RestNode):
    """A node to control the Phenom SEM device."""

    phenom = None
    config_model = PhenomNodeConfig
    config: PhenomNodeConfig = PhenomNodeConfig()
    module_version = "1.1.0"

    

    # TODO: Add intrinsic location(s)?

    def startup_handler(self) -> None:
        """Called to (re)initialize the node. Should be used to open connections to devices or initialize any other resources."""
        # self.init_resource_templates()
        # self.create_resources()

        # TODO: if no address specified: 
        # ip_address = ppi.FindPhenom(1).ip

        # Initialize phenom connection
        self.phenom = ppi.Phenom(
            self.config.phenom_ip_address,
            self.config.phenom_username,
            self.config.phenom_password,
        )
        self.logger.log_info("Phenom SEM connected.")
        time.sleep(1)  # TODO: Is this necessary?

        # Put instrument in operational mode
        # TODO: Do we want to do this here?
        self.phenom.Activate()
        self.logger.log_info("Phenom SEM activated.")


    def init_resource_templates(self) -> None:
        """Initialize resource templates used by this node module."""
        # TODO: Implement
        pass
        

    def create_resources(self) -> None:
        """Create resources used by this node."""
        # TODO: Implement
        pass


    def shutdown_handler(self) -> None:
        """Called to close connections to devices or clean up any other resources."""
        try:
            if self.phenom:
                del self.phenom
                self.phenom = None
        except Exception as err:
            self.logger.log_error(f"Error shutting down the Phenom Node: {err}")

    def state_handler(self) -> None:
        """Periodically checks the state of the Phenom device and updates the node's state."""

        try: 
            if self.phenom:
                instrument_mode = self.phenom.GetInstrumentMode()
                operational_mode = self.phenom.GetOperationalMode()
                sem_viewing_mode = self.phenom.GetSemViewingMode()
                hfw = self.phenom.GetHFW()  # magnification/horizontal field width (hfw) 

                self.node_state = {
                    "instrument_mode": str(instrument_mode),
                    "operational_mode": str(operational_mode),
                    "sem_viewing_mode": str(sem_viewing_mode),
                    "hfw": str(hfw),
                }
            else:
                self.logger.log_error("Phenom interface is not initialized")
                return

        except Exception as e:
            self.logger.log_warning(
                f"Error collecting state information in state handler: {e}."
            )

    # === MOVE COMMANDS ===
    @action(name="move_to_NavCam")
    def move_to_nav_cam(
        self
    ) -> None:
        """Move sample to NavCam."""
        self.phenom.MoveToNavCam()


    @action(name="move_to_SEM")
    def move_to_sem(
        self
    ) -> None:
        """Move sample to SEM."""
        self.phenom.MoveToSem()  # move sample to SEM
        time.sleep(7)  # wait for auto contrast and brightness

    @action(name="navigate_to")
    def navigate_to(
        self, 
        x: Annotated[float, "x coordinate in meters."] = 0,
        y: Annotated[float, "y coordinate in meters."] = 0,
    ) -> None:
        """Navigate to the specified x, y coordinates on the sample."""

        # TODO: Should the algorithm be an argument?
        self.phenom.MoveTo(x, y, algorithm = ppi.NavigationAlgorithm.BacklashOnly)

        return None

    @action(name="navigate_by")
    def navigate_to(
        self, 
        x: Annotated[float, "x distance to travel in meters."] = 0,
        y: Annotated[float, "y distance to travel in meters."] = 0,
    ) -> None:
        """Navigate the sample by moving the specified x and y distance from the current location."""

        # TODO: Should the algorithm be an argument?
        self.phenom.MoveBy(x, y, algorithm = ppi.NavigationAlgorithm.BacklashOnly)

        return None

    # === IMAGE CAPTURE COMMANDS ===
    @action(name="take_image_NavCam")
    def take_image_nav_cam(
        self, 
        nFrames: Annotated[int,"Number of NavCam image frames to average."] = 16,
        image_path: Annotated[
            str | None, 
            "Path location for saving the image file. Ex. example_image.tiff"
        ] = None,
        hfw: Annotated[float, "Horizontal field width (hfw) in meters."] = 10e-3,
        add_databar: Annotated[bool, "True to add databar to the image, False otherwise."] = False,
    ) -> Annotated[Path, "NavCam image path"]:
        """Acquire an image using the NavCam."""

        # TODO: Add move_to_nav_cam into this function?

        # Define image path if not specified
        if image_path in [None, "None", ""]: 
            timestamp = int(datetime.now().timestamp())
            image_path = f"{timestamp}_NavCam.tiff"
        
        # Set parameters
        acqCamParams = ppi.CamParams()  # create cam parameters
        acqCamParams.size = ppi.Size(912,912) # set image resolution
        acqCamParams.nFrames = nFrames  # set number of images to acquire

        # Set hfw (magnification)
        self.phenom.SetHFW(hfw)

        # Take image and set metadata 
        acqNavCam = self.phenom.NavCamAcquireImage(acqCamParams)  # take image
        acqNavCam.metadata.displayWidth = 0.5   # TODO: Does this need to be an argument?
        acqNavCam.metadata.dataBarLabel = "Label"  # TODO: Does this need to be an argument?
        if add_databar: 
            acqNavCam = ppi.AddDatabar(acqNavCam)

        # Save and return the image (can use full path)
        ppi.Save(acqNavCam, image_path)  
        return Path(image_path)


    @action(name="take_image_SEM")
    def take_image_SEM(
        self, 
        image_path: Annotated[
            str | None, 
            "Path location for saving the image file. Ex. example_image.tiff"
        ] = None,
        nFrames: Annotated[int,"Number of SEM image frames to average."] = 16,
        hdr: Annotated[bool, "True to use High Dynamic Range mode, False otherwise"] = False,
        add_databar: Annotated[bool, "True to add databar to the image, False otherwise."] = False
    ) -> Annotated[Path, "SEM image path"]:
        "Acquire an image with the SEM."

        # TODO: Which arguments are needed? 
        
        # Define image path if not specified
        if image_path in [None, "None", ""]: 
            timestamp = int(datetime.now().timestamp())
            image_path = f"{timestamp}_SEM.tiff"

        self.phenom.SemAutoFocus() # Autofocuses the SEM (which is the same as finding the optimal working distance)
        self.phenom.SemAutoContrastBrightness()

        # Acquire SEM image
        acqScanParams = ppi.ScanParams()
        acqScanParams.size = ppi.Size(1024,1024) # Change to 256 x 256 for SLADS  
        acqScanParams.detector = ppi.DetectorMode.All
        acqScanParams.nFrames = nFrames    #16 # number of frames to average for signal to noise improvement.
        acqScanParams.hdr= hdr    # False # a Boolean to use High Dynamic Range mode
        acqScanParams.scale = 1.0
        acq = self.phenom.SemAcquireImage(acqScanParams)
        acq.metadata.displayWidth = 0.5
        acq.metadata.dataBarLabel = "Label"
        if add_databar: 
            acq = ppi.AddDatabar(acq)

        # Save and return the image
        ppi.Save(acq, image_path)
        return Path(image_path)



if __name__ == "__main__":
    phenom_node = PhenomNode()
    phenom_node.start_node()
