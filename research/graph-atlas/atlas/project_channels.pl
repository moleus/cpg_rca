use strict;
use warnings;
use JSON::PP;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest);
use ReportChannels qw(channels target_terms contains_terms);

my $cache=shift or die 'expected Git and Jira cache root';
my (%case,%queries,%counts,%want,%hash,%targets,%logs);
my @waves=@ARGV ? @ARGV : qw(ninth tenth);
sub rows {
    my ($path,$each)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $header=<$h>);
    my @cols=split /,/,$header;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $each->(\%r);
    }
    close $h or die $!;
}

for my $wave (@waves) {
    die $wave unless $wave=~/^[a-z]+$/;
    rows("whole/results/$wave/eligibility.csv",sub {
        my $r=shift;
        return unless $r->{primary};
        my $k=$r->{issue};
        die $k if exists $case{$k} || $k!~/^([A-Z0-9]+)-\d+$/;
        $want{$wave}{$1}{$k}=1;
        $case{$k}={%$r,wave=>$wave};
    });
    rows("results/$wave-pairs.csv",sub {
        my $r=shift;
        $hash{$r->{issue}}=$r->{fields_sha256};
    });
    for my $project (sort keys %{$want{$wave}}) {
        my $ids=encode_json($want{$wave}{$project});
        my @files=sort glob "$cache/$wave/jira/$project/*.json";
        die "$project lacks Jira cache" unless @files;
        open my $h,'-|','jq','-c','--argjson','ids',$ids,'.issues[]|select($ids[.key])|[.key,.fields]',@files or die $!;
        while (<$h>) {
            my ($k,$f)=@{decode_json($_)};
            die "hash $k" if exists $queries{$k} || digest($f) ne $hash{$k};
            ($counts{$k},$queries{$k})=channels($f->{description});
        }
        close $h or die $!;
    }
    my $capture="whole/results/$wave/capture.csv";
    rows($capture,sub {my $r=shift; $logs{$r->{issue}}=$r->{logs}}) if -e $capture;
}
die 'missing observations' unless keys(%case) && keys(%case)==keys(%queries);
for my $wave (@waves) {
    open my $h,'-|','gzip','-dc',"whole/results/$wave/targets.tsv.gz" or die $!;
    die 'target header' unless <$h> eq "issue\tmethod\n";
    while (<$h>) {
        chomp;
        my ($k,$name)=split /\t/;
        next unless exists $case{$k};
        die $k if exists $targets{$k}{$name};
        $targets{$k}{$name}=target_terms($name);
    }
    close $h or die $!;
}

sub covered {
    my ($k,$from,$index)=@_;
    my $q=$queries{$from}[$index];
    my ($method,$class,$either)=(0,0,0);
    for my $target (values %{$targets{$k}}) {
        my $m=contains_terms($q,$target->[0]);
        my $c=contains_terms($q,$target->[1]);
        $method+=$m;
        $class+=$c;
        $either+=($m||$c);
    }
    return ($method,$class,$either);
}

my @modes=qw(log exception trace description);
my @cols=map {my $m=$_; map {"$m.$_"} qw(method class either placebo)} @modes;
print join(',',qw(issue wave repo gold logs exceptions frames peers),@cols),"\n";
for my $k (sort keys %case) {
    my $r=$case{$k};
    die "labels $k" unless keys(%{$targets{$k}})==$r->{gold};
    die "logs $k" if exists $logs{$k} && $counts{$k}[0]!=$logs{$k};
    my @peers=grep {$_ ne $k && $case{$_}{repo} eq $r->{repo}} sort keys %case;
    my @fields;
    for my $i (0..$#modes) {
        my @local=covered($k,$k,$i);
        my $control=grep {(covered($k,$_,$i))[2]>0} @peers;
        push @fields,@local,$control;
    }
    print join(',',$k,@$r{qw(wave repo gold)},@{$counts{$k}},scalar(@peers),@fields),"\n";
}
