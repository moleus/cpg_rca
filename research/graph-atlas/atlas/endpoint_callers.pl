use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $root='whole/results/original-witness';
my $old=index_by('results/caller-lines.tsv',qw(issue stem method line callee));
my (%up,%down,%legacy);
for my $x (rows('results/frame-links.tsv')) {
    my $from=join '/',@$x{qw(issue stem method line)};
    my $inner=join '/',@$x{qw(issue inner_stem inner_method inner_line)};
    my $format=$x->{format};
    die $from unless $format=~/^(plain|stamped)$/ && $x->{count}>0;
    $legacy{"$from/$x->{callee}"}+=$x->{count} if $format eq 'plain';
    $down{$from}{$format}{$x->{callee}}=1;
    $up{$inner}{$x->{stem}}=1 if $x->{inner_line}>0;
}
for my $key (keys %$old) {
    die "legacy $key" unless delete($legacy{$key})==$old->{$key}{count};
}
die 'extra plain pairs' if keys %legacy;
my $roots=index_by("$root/roots.csv.gz",qw(issue method_id));
my $cases=index_by('results/first-exit.csv',qw(issue method_id mode));
my %paths;
for my $s (rows("$root/steps.csv.gz")) {
    next unless $s->{rule} eq 'shortest' && $s->{mode} eq 'receiver';
    my $key=join '/',@$s{qw(issue method_id mode)};
    next unless $cases->{$key}{frame_line};
    my $path=$paths{$key}//=[];
    die $key unless $s->{step}==@$path;
    push @$path,$s;
}
print join(',',qw(issue method_id strict compatible first_old endpoint_id endpoint_line plain stamped incoming caller_stems stem_match)),"\n";
for my $key (sort keys %$cases) {
    my $p=$cases->{$key};
    next unless $p->{frame_line} && $p->{mode} eq 'receiver';
    my $a=delete $paths{$key};
    die "path $key" unless @$a==$p->{steps}+1;
    my $end=$a->[-1];
    my $owner=$end->{owner};
    my $root_name=$roots->{"$p->{issue}/$owner"}{method};
    my ($stem,$name)=$root_name=~m{(?:^|/)([^/]+)\.java:\d+-\d+ (.+)$};
    die $key unless defined $name;
    my $frame=join '/',$p->{issue},$stem,$name,$end->{line};
    my @out;
    for my $format (qw(plain stamped)) {
        my $calls=$down{$frame}{$format};
        push @out,(!$calls || $end->{op} ne 'call' || !length($end->{name})) ? '' :
            0+!!$calls->{$end->{name}};
    }
    die "callee $key" unless ($out[0] || 0)==$p->{callee_match};
    my $j=$#$a;
    --$j while $j>0 && $a->[$j-1]{owner}==$owner;
    die "entry $key" unless $j;
    my $site=$a->[$j-1];
    my $callers=$up{$frame}//{};
    my $match='';
    if ($site->{edge} eq 'argument' && $site->{owner} && keys %$callers) {
        my ($where)=$site->{file}=~m{(?:^|/)([^/]+)\.java$};
        die "parent $key" unless defined($where) && $a->[$j]{op} eq 'parameter';
        $match=0+!!$callers->{$where};
    }
    print join(',',@$p{qw(issue method_id strict compatible first_old)},@$end{qw(id line)},
        @out,$site->{edge},scalar(keys %$callers),$match),"\n";
}
die 'leftover paths' if keys %paths;
