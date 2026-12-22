use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);
use FindBin;
use Fcntl qw(O_WRONLY O_CREAT O_EXCL);

my ($dir)=@ARGV;
die "expected fresh reader path" unless @ARGV==1;
system($^X,"$FindBin::Bin/stage_twentyfirst.pl",$dir)==0 or die 'initial reader';

sub extend {
    my ($name,$sha,@edits)=@_;
    my $path="$dir/$name.pl";
    open my $h,'<:raw',$path or die $!;
    local $/;
    my $text=<$h>;
    close $h or die $!;
    die $path unless sha256_hex($text) eq $sha;
    while (@edits) {
        my ($from,$to)=splice(@edits,0,2);
        die "$name $from" unless ($text=~s/\Q$from\E/$to/g)==1;
    }
    sysopen my $out,"$path.next",O_WRONLY|O_CREAT|O_EXCL or die $!;
    print $out $text;
    close $out or die $!;
    rename "$path.next",$path or die $!;
}

extend('intake_boundary','4fa1cb06b2b5d5cc0beec3551aa63455c4cfbeb9cad6faa5691acf491aa97da2',
    'frame_timely frame_java);','frame_timely frame_java unselected_java);',
    'die "$q Java" if $p=~/\.java$/;', '$types{java}=1 if $p=~/\.java$/;',
    '++$n{no_java};',q{if ($types{java}) {++$n{unselected_java}; next}
                ++$n{no_java};},
    '($n{no_java}//0)+','($n{no_java}//0)+($n{unselected_java}//0)+');

extend('linked_trees','5827d074e5beb00cd077de7777c83723a12a623f2abe833fb5dbc296cc42eae5',
    '(parquet-testing|arrow-testing)','(parquet-testing|arrow-testing|maven)',
    'die "module $p" unless $repo;',q{die "module $p" unless $repo;
            my %allowed=(
                'maven/maven3'=>'9366ea7ba16c834e5fd74965dc10c184ca0ccb50',
                'maven/maven4'=>'b0d9497595d7ba6d825d07d0f252fff71b9a2635');
            die "unexpected $repo $p" unless $repo eq 'maven' && $c->{issue} eq 'MBUILDCACHE-15'
                && $files->{'.gitmodules'}[1] eq '93f16fefe7a24ba87f800b740d2a50088d42f816'
                && $allowed{$p} && $obj eq $allowed{$p};});

extend('file_graph','170f427b4a9f4ed8a7da4e47bc2c7e6b8686f8ca06f4ff5dbed350cffe964197',
    'submodules nested directories','submodules nested nested_java directories',
    '$kind=kind($path);',q{$kind=kind($path);
                    $kind='nested_java' if $dir && $kind eq 'java';});
