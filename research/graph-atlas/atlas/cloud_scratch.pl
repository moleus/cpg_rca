use strict;
use warnings FATAL => 'all';
use Cwd qw(abs_path);

sub volume {
    my ($path)=@_;
    die 'expected directory' unless defined $path && -d $path;
    my @s=stat($path);
    die $path unless @s;
    return $s[0];
}

sub prepare {
    my ($durable,$scratch,$cache)=@_;
    my $dev=volume($scratch);
    die 'scratch is on durable volume' if volume($durable)==$dev;
    die 'cache is on another volume' unless volume($cache)==$dev;
    die 'scratch directory is not private' unless -O $scratch && ((stat($scratch))[2] & 0077)==0;
    $ENV{TMPDIR}=abs_path($scratch) // die $scratch;
    my $n=$ENV{GIT_CONFIG_COUNT}//0;
    die 'invalid configuration count' unless $n=~/^\d+$/;
    for my $pair (['gc.auto','0'],['maintenance.auto','false']) {
        @ENV{"GIT_CONFIG_KEY_$n","GIT_CONFIG_VALUE_$n"}=@$pair;
        $n++;
    }
    $ENV{GIT_CONFIG_COUNT}=$n;
}

sub snapshot {
    my ($tag,@paths)=@_;
    print STDERR "$tag\n";
    open my $fh,'-|','df','-Pk',@paths or die $!;
    print STDERR $_ while <$fh>;
    close $fh or die 'df failed';
}

sub run {
    my ($durable,$scratch,$cache,@command)=@_;
    die 'usage: durable scratch cache command [arg...]' unless @command;
    prepare($durable,$scratch,$cache);
    snapshot('before',$durable,$scratch,$cache);
    my $s=system {$command[0]} @command;
    snapshot('after',$durable,$scratch,$cache);
    die 'child failed' if $s<0;
    exit(($s & 127) ? 128+($s & 127) : $s>>8);
}
run(@ARGV) unless caller;
1;
