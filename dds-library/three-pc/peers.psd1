@{
    Domain = 72
    Topic = 'UtcsVehicleStatusThreePC'
    Nodes = @{
        desktop  = @{ Id = 'sim-1'; Address = '192.168.0.82'; Port = 5001 }
        laptop   = @{ Id = 'sim-2'; Address = '192.168.0.37'; Port = 5000 }
        desktop2 = @{ Id = 'sim-3'; Address = '192.168.0.20'; Port = 5002 }
    }
}
