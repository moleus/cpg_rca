use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use IPC::Open2;

my ($d)=@ARGV;
die "expected intake 19 cache" unless @ARGV==1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
$ENV{GIT_TERMINAL_PROMPT}=0;
my %need;
for my $c (rows('results/nineteenth-census.csv')) {
    next unless $c->{links} || $c->{submodules};
    my $repo=$c->{repo};
    die $repo unless $repo =~ /^[a-zA-Z0-9][a-zA-Z0-9._-]*$/ && $c->{tree} =~ /^[a-f0-9]{40}$/;
    local $ENV{GIT_NO_LAZY_FETCH}=1;
    open my $h,'-|','git','-C',"$d/$repo.git",'ls-tree','-r','-z',$c->{tree} or die $!;
    local $/="\0";
    while (<$h>) {
        chomp;
        if (/^120000 blob ([a-f0-9]{40})\t/ || /^100644 blob ([a-f0-9]{40})\t\.gitmodules$/) {
            $need{$repo}{$1}=1;
        }
    }
    close $h or die $repo;
}
for my $repo (sort keys %need) {
    my @ids=sort keys %{$need{$repo}};
    my $pid=open2(my $out,my $in,'git','-C',"$d/$repo.git",
        '-c','url.https://github.com/apache/.insteadOf=https://github.com/apache/',
        '-c','http.version=HTTP/1.1','-c','http.lowSpeedLimit=100','-c','http.lowSpeedTime=45',
        'cat-file','--batch-check');
    for my $id (@ids) {
        print $in "$id\n";
        my $line=<$out>;
        die $id unless $line =~ /^\Q$id\E blob (\d+)$/ && $1<=4096;
    }
    close $in or die $!;
    close $out or die $!;
    waitpid($pid,0)==$pid && $?==0 or die $repo;
    print "$repo ",scalar(@ids),"\n";
}
